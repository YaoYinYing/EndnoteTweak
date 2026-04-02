#!/usr/bin/env python3
import csv
import sqlite3
import subprocess
import sys
import time
import urllib.parse
from pathlib import Path

THIS_DIR = Path(__file__).resolve().parent
PKG_DIR = THIS_DIR / "endnote_rescue"
sys.path.insert(0, str(PKG_DIR))

from common import (  # noqa: E402
    configure_connection,
    curl_json,
    normalize_text,
    normalize_whitespace,
    parse_crossref_message,
    parse_openalex_item,
    rebuild_refs_ord_index,
    title_matches,
)


def search_crossref(title, author):
    url = (
        "https://api.crossref.org/works?rows=8&query.title="
        + urllib.parse.quote(title)
        + "&query.author="
        + urllib.parse.quote(author)
    )
    payload = curl_json(url)
    for item in payload["message"]["items"]:
        parsed = parse_crossref_message(item)
        if title_matches(parsed["title"], title):
            return parsed
    return None


def search_openalex(title):
    url = "https://api.openalex.org/works?search=" + urllib.parse.quote(title) + "&per-page=8"
    payload = curl_json(url)
    for item in payload["results"]:
        parsed = parse_openalex_item(item)
        if title_matches(parsed["title"], title):
            return parsed
    return None


def main():
    db_path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("My EndNote Library copy.enl")
    csv_path = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("audit_final_fullsync/fix_harder_without_doi.csv")
    out_dir = Path(sys.argv[3]) if len(sys.argv) > 3 else Path("audit_non_doi_rescue")
    out_dir.mkdir(parents=True, exist_ok=True)

    rows = list(csv.DictReader(csv_path.open()))
    candidates = [r for r in rows if r["title"].strip() and r["author"].strip()]

    conn = configure_connection(sqlite3.connect(str(db_path)))
    cur = conn.cursor()
    cur.execute("DROP INDEX IF EXISTS refs_ord_keys_index")
    conn.commit()

    applied = []
    unresolved = []

    for row in candidates:
        ref_id = int(row["id"])
        title = normalize_whitespace(row["title"])
        author = normalize_whitespace(row["author"])

        try:
            match = search_crossref(title, author)
        except subprocess.CalledProcessError:
            match = None
        if not match:
            try:
                match = search_openalex(title)
            except subprocess.CalledProcessError:
                match = None

        if not match:
            unresolved.append({"id": ref_id, "title": title, "author": author, "reason": "no_exact_match"})
            continue

        cur.execute(
            """
            UPDATE refs
            SET author = CASE WHEN ? <> '' THEN ? ELSE author END,
                year = CASE WHEN ? <> '' THEN ? ELSE year END,
                title = CASE WHEN ? <> '' THEN ? ELSE title END,
                secondary_title = CASE WHEN ? <> '' THEN ? ELSE secondary_title END,
                url = CASE WHEN ? <> '' THEN ? ELSE url END,
                electronic_resource_number = CASE WHEN ? <> '' THEN ? ELSE electronic_resource_number END,
                volume = CASE WHEN ? <> '' THEN ? ELSE volume END,
                number = CASE WHEN ? <> '' THEN ? ELSE number END,
                pages = CASE WHEN ? <> '' THEN ? ELSE pages END,
                record_last_updated = unixepoch()
            WHERE id = ?
            """,
            (
                match["author"], match["author"],
                match["year"], match["year"],
                match["title"], match["title"],
                match["journal"], match["journal"],
                match["url"], match["url"],
                match["doi"], match["doi"],
                match["volume"], match["volume"],
                match["issue"], match["issue"],
                match["pages"], match["pages"],
                ref_id,
            ),
        )
        applied.append(
            {
                "id": ref_id,
                "title": title,
                "source": match["source"],
                "new_doi": match["doi"],
                "new_year": match["year"],
                "new_journal": match["journal"],
                "new_volume": match["volume"],
                "new_issue": match["issue"],
                "new_pages": match["pages"],
            }
        )
        conn.commit()
        time.sleep(0.4)

    rebuild_refs_ord_index(cur)
    conn.commit()
    conn.close()

    with (out_dir / "applied.csv").open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(
            fh,
            fieldnames=["id", "title", "source", "new_doi", "new_year", "new_journal", "new_volume", "new_issue", "new_pages"],
        )
        writer.writeheader()
        writer.writerows(applied)

    with (out_dir / "unresolved.csv").open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=["id", "title", "author", "reason"])
        writer.writeheader()
        writer.writerows(unresolved)

    print(f"Applied {len(applied)} title-based rescues")
    print(f"Unresolved {len(unresolved)} searchable non-DOI records")


if __name__ == "__main__":
    main()
