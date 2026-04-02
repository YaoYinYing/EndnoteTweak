#!/usr/bin/env python3
import json
import re
import sqlite3
import subprocess
import urllib.parse


YEAR_RE = re.compile(r"([12][0-9]{3})")


def normalize_text(value):
    if value is None:
        return ""
    return str(value)


def normalize_whitespace(value):
    return " ".join(normalize_text(value).replace("\r", " ").replace("\n", " ").split())


def endnote_collation(a, b):
    a = normalize_text(a).casefold()
    b = normalize_text(b).casefold()
    if a < b:
        return -1
    if a > b:
        return 1
    return 0


def en_make_sort_key(value, _sort_type, _flags):
    return normalize_text(value).casefold()


def extract_year(value):
    match = YEAR_RE.search(normalize_text(value))
    return match.group(1) if match else ""


def format_author_name(author):
    family = normalize_whitespace(author.get("family", ""))
    given = normalize_whitespace(author.get("given", ""))
    if not family and not given:
        return ""
    if not given:
        return family
    initials = []
    for token in given.replace("-", " - ").split():
        if token == "-":
            if initials:
                initials[-1] = initials[-1] + "-"
            continue
        if token and token[0].isalpha():
            initials.append(f"{token[0]}.")
    return f"{family}, {' '.join(initials)}".strip().rstrip(",")


def format_author_field(authors):
    names = [format_author_name(author) for author in authors or []]
    return "\r".join(name for name in names if name)


def is_blank(value):
    return normalize_text(value).strip() == ""


def is_junk_issue(value):
    text = normalize_text(value).strip()
    return text.startswith("Volume ") or "eid =" in text


def is_junk_pages(value):
    return normalize_text(value).strip() == "NA-NA"


def configure_connection(conn):
    conn.row_factory = sqlite3.Row
    conn.create_collation("ENCI_Base", endnote_collation)
    conn.create_collation("ENCIN_Base", endnote_collation)
    conn.create_function("EN_MAKE_SORT_KEY", 3, en_make_sort_key)
    return conn


def rebuild_refs_ord_index(cur):
    cur.execute("DROP INDEX IF EXISTS refs_ord_keys_index")
    cur.execute(
        """
        CREATE INDEX IF NOT EXISTS refs_ord_keys_index
        ON refs_ord(ro_trash_state, ro_key_3 DESC, ro_key_2 DESC, ro_id DESC)
        """
    )


def curl_json(url, max_time="20"):
    out = subprocess.check_output(
        [
            "curl",
            "-sS",
            "--http1.1",
            "--retry",
            "2",
            "--retry-all-errors",
            "--retry-delay",
            "1",
            "--connect-timeout",
            "5",
            "--max-time",
            str(max_time),
            url,
        ],
        text=True,
    )
    return json.loads(out)


def crossref_lookup_by_doi(doi):
    url = "https://api.crossref.org/works/" + urllib.parse.quote(doi, safe="")
    payload = curl_json(url, max_time="12")
    return parse_crossref_message(payload.get("message", {}))


def parse_crossref_message(msg):
    year = ""
    for key in ("issued", "published-print", "published-online", "published"):
        parts = msg.get(key, {}).get("date-parts", [])
        if parts and parts[0]:
            year = str(parts[0][0])
            break
    title = normalize_whitespace((msg.get("title") or [""])[0])
    doi = normalize_text(msg.get("DOI", "")).strip()
    return {
        "source": "crossref",
        "doi": doi,
        "url": f"https://doi.org/{doi}" if doi else normalize_text(msg.get("URL", "")).strip(),
        "author": format_author_field(msg.get("author", [])),
        "year": year,
        "title": title,
        "journal": normalize_whitespace((msg.get("container-title") or [""])[0]),
        "volume": normalize_text(msg.get("volume", "")).strip(),
        "issue": normalize_text(msg.get("issue", "")).strip(),
        "pages": normalize_text(msg.get("page", "")).strip(),
    }


def normalize_title_key(title):
    return re.sub(r"[^a-z0-9]+", "", normalize_whitespace(title).casefold())


def title_matches(a, b):
    return normalize_title_key(a) and normalize_title_key(a) == normalize_title_key(b)


def parse_openalex_item(item):
    biblio = item.get("biblio", {}) or {}
    first = normalize_text(biblio.get("first_page", "")).strip()
    last = normalize_text(biblio.get("last_page", "")).strip()
    pages = ""
    if first and last:
        pages = f"{first}-{last}"
    elif first:
        pages = first
    doi_url = normalize_text(item.get("doi", "")).strip()
    doi = doi_url.removeprefix("https://doi.org/").removeprefix("http://doi.org/")
    source = ((item.get("primary_location") or {}).get("source") or {})
    return {
        "source": "openalex",
        "doi": doi,
        "url": doi_url,
        "author": format_openalex_authors(item.get("authorships", [])),
        "year": normalize_text(item.get("publication_year", "")).strip(),
        "title": normalize_whitespace(item.get("display_name", "")),
        "journal": normalize_whitespace(source.get("display_name", "")),
        "volume": normalize_text(biblio.get("volume", "")).strip(),
        "issue": normalize_text(biblio.get("issue", "")).strip(),
        "pages": pages,
    }


def format_openalex_authors(authorships):
    names = []
    for authorship in authorships or []:
        author = authorship.get("author", {})
        display_name = normalize_whitespace(author.get("display_name", ""))
        if display_name:
            names.append(display_name)
    if not names:
        return ""
    formatted = []
    for display_name in names:
        if "," in display_name:
            formatted.append(display_name)
            continue
        parts = display_name.split()
        if not parts:
            continue
        family = parts[-1]
        initials = " ".join(f"{p[0]}." for p in parts[:-1] if p and p[0].isalpha())
        formatted.append(f"{family}, {initials}".strip().rstrip(","))
    return "\r".join(formatted)
