#!/bin/zsh
set -euo pipefail

DB="${1:-My EndNote Library copy.enl}"
OUT_DIR="${2:-audit}"

mkdir -p "$OUT_DIR"

sqlite3 -header -csv "$DB" "
select 'total_refs' as metric, count(*) as n from refs
union all
select 'year_missing', count(*) from refs where trim(year) = ''
union all
select 'volume_missing', count(*) from refs where trim(volume) = ''
union all
select 'issue_missing', count(*) from refs where trim(number) = ''
union all
select 'pages_missing', count(*) from refs where trim(pages) = ''
union all
select 'doi_missing', count(*) from refs where trim(electronic_resource_number) = '';
" > "$OUT_DIR/summary.csv"

sqlite3 -header -csv "$DB" "
select
  id,
  reference_type,
  year,
  volume,
  number as issue,
  pages,
  electronic_resource_number as doi,
  replace(replace(author, char(13), '; '), char(10), '; ') as author,
  replace(replace(title, char(13), ' '), char(10), ' ') as title
from refs
where trim(year) = ''
   or trim(volume) = ''
   or trim(number) = ''
   or trim(pages) = ''
order by id;
" > "$OUT_DIR/missing_fields.csv"

sqlite3 -header -csv "$DB" "
select
  id,
  reference_type,
  year,
  volume,
  number as issue,
  pages,
  electronic_resource_number as doi,
  replace(replace(author, char(13), '; '), char(10), '; ') as author,
  replace(replace(title, char(13), ' '), char(10), ' ') as title
from refs
where (trim(year) = ''
    or trim(volume) = ''
    or trim(number) = ''
    or trim(pages) = '')
  and trim(electronic_resource_number) <> ''
order by id;
" > "$OUT_DIR/fix_first_with_doi.csv"

sqlite3 -header -csv "$DB" "
select
  id,
  reference_type,
  year,
  volume,
  number as issue,
  pages,
  electronic_resource_number as doi,
  replace(replace(author, char(13), '; '), char(10), '; ') as author,
  replace(replace(title, char(13), ' '), char(10), ' ') as title
from refs
where (trim(year) = ''
    or trim(volume) = ''
    or trim(number) = ''
    or trim(pages) = '')
  and trim(electronic_resource_number) = ''
order by id;
" > "$OUT_DIR/fix_harder_without_doi.csv"

sqlite3 -header -csv "$DB" "
select
  id,
  year,
  replace(replace(title, char(13), ' '), char(10), ' ') as title
from refs
where trim(year) <> ''
  and year not glob '[1-2][0-9][0-9][0-9]'
order by id;
" > "$OUT_DIR/malformed_year.csv"

sqlite3 -header -csv "$DB" "
select
  id,
  volume,
  number as issue,
  pages,
  replace(replace(title, char(13), ' '), char(10), ' ') as title
from refs
where (trim(volume) <> '' and volume glob '*[^0-9A-Za-z.-]*')
   or (trim(number) <> '' and number glob '*[^0-9A-Za-z.-]*')
   or (trim(pages) <> '' and pages not glob '*[0-9]*')
order by id;
" > "$OUT_DIR/malformed_biblio_fields.csv"

echo "Wrote:"
echo "  $OUT_DIR/summary.csv"
echo "  $OUT_DIR/missing_fields.csv"
echo "  $OUT_DIR/fix_first_with_doi.csv"
echo "  $OUT_DIR/fix_harder_without_doi.csv"
echo "  $OUT_DIR/malformed_year.csv"
echo "  $OUT_DIR/malformed_biblio_fields.csv"
