#!/usr/bin/env python3
import csv
import concurrent.futures
import os
import random
import sqlite3
import sys
import time
from pathlib import Path

THIS_DIR = Path(__file__).resolve().parent
PKG_DIR = THIS_DIR / "endnote_rescue"
sys.path.insert(0, str(PKG_DIR))

from common import (  # noqa: E402
    configure_connection,
    crossref_lookup_by_doi,
    extract_year,
    is_blank,
    is_junk_issue,
    is_junk_pages,
    normalize_text,
    normalize_whitespace,
    rebuild_refs_ord_index,
)


def main():
    db_path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("My EndNote Library copy.enl")
    out_dir = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("audit")
    limit = int(os.environ.get("ENDNOTE_FIX_LIMIT", "0"))
    min_id = int(os.environ.get("ENDNOTE_FIX_MIN_ID", "0"))
    mode = os.environ.get("ENDNOTE_FIX_MODE", "all")
    jitter_min = float(os.environ.get("ENDNOTE_FIX_JITTER_MIN", "0.2"))
    jitter_max = float(os.environ.get("ENDNOTE_FIX_JITTER_MAX", "0.9"))
    rebuild_index = os.environ.get("ENDNOTE_REBUILD_REFS_ORD_INDEX", "1") == "1"
    fetch_workers = int(os.environ.get("ENDNOTE_FIX_FETCH_WORKERS", "1"))
    out_dir.mkdir(parents=True, exist_ok=True)

    conn = configure_connection(sqlite3.connect(str(db_path)))
    cur = conn.cursor()
    if rebuild_index:
        cur.execute("DROP INDEX IF EXISTS refs_ord_keys_index")
        conn.commit()

    predicates = []
    if mode == "volpages":
        predicates.append("(trim(volume) = '' OR trim(pages) = '')")
    elif mode == "full_doi":
        predicates.append("trim(electronic_resource_number) <> ''")
    if min_id > 0:
        predicates.append(f"id >= {min_id}")

    where_clause = "WHERE " + " AND ".join(predicates) if predicates else ""
    limit_clause = f"LIMIT {limit}" if limit > 0 else ""

    rows = cur.execute(
        f"""
        SELECT id, author, year, title, secondary_title, url, volume, number, pages, electronic_resource_number
        FROM refs
        {where_clause}
        ORDER BY id
        {limit_clause}
        """
    ).fetchall()

    def needs_crossref(row):
        year = normalize_text(row["year"])
        volume = normalize_text(row["volume"])
        issue = normalize_text(row["number"])
        pages = normalize_text(row["pages"])
        doi = normalize_text(row["electronic_resource_number"]).strip()
        if not doi:
            return False
        if mode == "full_doi":
            return True
        return is_blank(year) or is_blank(volume) or is_blank(issue) or is_blank(pages)

    dois_to_fetch = []
    seen = set()
    for row in rows:
        doi = normalize_text(row["electronic_resource_number"]).strip()
        if needs_crossref(row) and doi and doi not in seen:
            seen.add(doi)
            dois_to_fetch.append(doi)

    def fetch_one(doi):
        try:
            meta = crossref_lookup_by_doi(doi)
        except Exception:
            meta = None
        time.sleep(random.uniform(jitter_min, jitter_max))
        return doi, meta

    doi_cache = {}
    if fetch_workers > 1 and dois_to_fetch:
        with concurrent.futures.ThreadPoolExecutor(max_workers=fetch_workers) as pool:
            for doi, meta in pool.map(fetch_one, dois_to_fetch):
                doi_cache[doi] = meta
    else:
        for doi in dois_to_fetch:
            doi_cache[doi] = fetch_one(doi)[1]

    changes = []
    for row in rows:
        ref_id = row["id"]
        author = normalize_text(row["author"])
        year = normalize_text(row["year"])
        title = normalize_whitespace(row["title"])
        journal = normalize_whitespace(row["secondary_title"])
        url = normalize_text(row["url"]).strip()
        volume = normalize_text(row["volume"])
        issue = normalize_text(row["number"])
        pages = normalize_text(row["pages"])
        doi = normalize_text(row["electronic_resource_number"]).strip()

        new_author = author
        new_year = year
        new_title = title
        new_journal = journal
        new_url = url
        new_volume = volume
        new_issue = issue
        new_pages = pages
        reasons = []

        extracted_year = extract_year(year)
        if extracted_year and extracted_year != year.strip():
            new_year = extracted_year
            reasons.append("normalized_year")

        if is_junk_issue(issue):
            new_issue = ""
            reasons.append("cleared_junk_issue")

        if is_junk_pages(pages):
            new_pages = ""
            reasons.append("cleared_junk_pages")

        if doi and (mode == "full_doi" or is_blank(new_year) or is_blank(new_volume) or is_blank(new_issue) or is_blank(new_pages)):
            meta = doi_cache.get(doi)
            if meta:
                if mode == "full_doi":
                    if meta["author"] and meta["author"] != author:
                        new_author = meta["author"]
                        reasons.append("synced_author_from_crossref")
                    if meta["year"] and meta["year"] != new_year:
                        new_year = meta["year"]
                        reasons.append("synced_year_from_crossref")
                    if meta["title"] and meta["title"] != new_title:
                        new_title = meta["title"]
                        reasons.append("synced_title_from_crossref")
                    if meta["journal"] and meta["journal"] != new_journal:
                        new_journal = meta["journal"]
                        reasons.append("synced_journal_from_crossref")
                    if meta["url"] and meta["url"] != new_url:
                        new_url = meta["url"]
                        reasons.append("synced_url_from_crossref")
                    if meta["volume"] and meta["volume"] != new_volume:
                        new_volume = meta["volume"]
                        reasons.append("synced_volume_from_crossref")
                    if meta["issue"] and meta["issue"] != new_issue:
                        new_issue = meta["issue"]
                        reasons.append("synced_issue_from_crossref")
                    if meta["pages"] and meta["pages"] != new_pages:
                        new_pages = meta["pages"]
                        reasons.append("synced_pages_from_crossref")
                if is_blank(new_year) and meta["year"]:
                    new_year = meta["year"]
                    reasons.append("filled_year_from_crossref")
                if is_blank(new_volume) and meta["volume"]:
                    new_volume = meta["volume"]
                    reasons.append("filled_volume_from_crossref")
                if is_blank(new_issue) and meta["issue"]:
                    new_issue = meta["issue"]
                    reasons.append("filled_issue_from_crossref")
                if is_blank(new_pages) and meta["pages"]:
                    new_pages = meta["pages"]
                    reasons.append("filled_pages_from_crossref")

        if (new_author, new_year, new_title, new_journal, new_url, new_volume, new_issue, new_pages) != (
            author, year, title, journal, url, volume, issue, pages
        ):
            cur.execute(
                """
                UPDATE refs
                SET author = ?, year = ?, title = ?, secondary_title = ?, url = ?,
                    volume = ?, number = ?, pages = ?, record_last_updated = unixepoch()
                WHERE id = ?
                """,
                (new_author, new_year, new_title, new_journal, new_url, new_volume, new_issue, new_pages, ref_id),
            )
            changes.append(
                {
                    "id": ref_id,
                    "doi": doi,
                    "old_author": author,
                    "new_author": new_author,
                    "old_year": year,
                    "new_year": new_year,
                    "old_title": title,
                    "new_title": new_title,
                    "old_journal": journal,
                    "new_journal": new_journal,
                    "old_url": url,
                    "new_url": new_url,
                    "old_volume": volume,
                    "new_volume": new_volume,
                    "old_issue": issue,
                    "new_issue": new_issue,
                    "old_pages": pages,
                    "new_pages": new_pages,
                    "reasons": ";".join(reasons),
                }
            )
            if len(changes) % 25 == 0:
                conn.commit()

    conn.commit()
    if rebuild_index:
        rebuild_refs_ord_index(cur)
        conn.commit()

    with (out_dir / "applied_changes.csv").open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(
            fh,
            fieldnames=[
                "id", "doi", "old_author", "new_author", "old_year", "new_year",
                "old_title", "new_title", "old_journal", "new_journal",
                "old_url", "new_url", "old_volume", "new_volume",
                "old_issue", "new_issue", "old_pages", "new_pages", "reasons",
            ],
        )
        writer.writeheader()
        writer.writerows(changes)

    summary = cur.execute(
        """
        SELECT 'total_refs' AS metric, count(*) AS n FROM refs
        UNION ALL
        SELECT 'year_missing', count(*) FROM refs WHERE trim(year) = ''
        UNION ALL
        SELECT 'volume_missing', count(*) FROM refs WHERE trim(volume) = ''
        UNION ALL
        SELECT 'issue_missing', count(*) FROM refs WHERE trim(number) = ''
        UNION ALL
        SELECT 'pages_missing', count(*) FROM refs WHERE trim(pages) = ''
        UNION ALL
        SELECT 'doi_missing', count(*) FROM refs WHERE trim(electronic_resource_number) = ''
        """
    ).fetchall()

    with (out_dir / "post_fix_summary.csv").open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["metric", "n"])
        for row in summary:
            writer.writerow([row["metric"], row["n"]])

    print(f"Applied {len(changes)} updates")
    print(f"Wrote {out_dir / 'applied_changes.csv'}")
    print(f"Wrote {out_dir / 'post_fix_summary.csv'}")


if __name__ == "__main__":
    main()
