#!/usr/bin/env python3
import shutil
import sqlite3
import sys
import tempfile
from pathlib import Path

THIS_DIR = Path(__file__).resolve().parent
PKG_DIR = THIS_DIR / "endnote_rescue"
sys.path.insert(0, str(PKG_DIR))

from common import configure_connection, rebuild_refs_ord_index  # noqa: E402


SAMPLE_IDS = [9, 11, 15, 18, 23, 27, 57, 1701]


def copy_seed(source_db: Path, source_sdb: Path, out_db: Path, out_data_dir: Path):
    out_data_sdb = out_data_dir / "sdb"
    out_data_sdb.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source_db, out_db)
    shutil.copy2(source_sdb, out_data_sdb / "sdb.eni")


def prune_library(db_path: Path):
    conn = configure_connection(sqlite3.connect(str(db_path)))
    cur = conn.cursor()
    cur.execute("DROP INDEX IF EXISTS refs_ord_keys_index")
    keep = ",".join(str(x) for x in SAMPLE_IDS)

    cur.execute("DELETE FROM file_res")
    cur.execute(f"DELETE FROM ref_props WHERE refs_id NOT IN ({keep})")
    cur.execute(f"DELETE FROM ret_watch WHERE refs_id NOT IN ({keep})")
    cur.execute(f"DELETE FROM refs_ord WHERE ro_id NOT IN ({keep})")
    cur.execute(f"DELETE FROM tag_members WHERE rowid NOT IN ({keep})")
    cur.execute(f"DELETE FROM refs WHERE id NOT IN ({keep})")

    cur.execute("DELETE FROM groups")
    cur.execute("DELETE FROM tag_groups")
    cur.execute("DELETE FROM sync")
    cur.execute("DELETE FROM csort")
    cur.execute("DELETE FROM terms")
    cur.execute("DELETE FROM jterms")
    cur.execute("DELETE FROM file_res WHERE refs_id NOT IN (SELECT id FROM refs)")
    cur.execute("DELETE FROM ref_props WHERE refs_id NOT IN (SELECT id FROM refs)")
    cur.execute("DELETE FROM ret_watch WHERE refs_id NOT IN (SELECT id FROM refs)")
    cur.execute("DELETE FROM refs_ord WHERE ro_id NOT IN (SELECT id FROM refs)")
    cur.execute("DELETE FROM tag_members WHERE rowid NOT IN (SELECT id FROM refs)")

    rebuild_refs_ord_index(cur)
    conn.commit()
    conn.close()


def compact_library(db_path: Path):
    temp_dir = Path(tempfile.mkdtemp(prefix="endnote_fixture_vacuum_"))
    compact_path = temp_dir / db_path.name
    conn = configure_connection(sqlite3.connect(str(db_path)))
    escaped = str(compact_path).replace("'", "''")
    conn.execute(f"VACUUM INTO '{escaped}'")
    conn.close()
    shutil.copy2(compact_path, db_path)
    shutil.rmtree(temp_dir)


def corrupt_fixture(db_path: Path):
    conn = configure_connection(sqlite3.connect(str(db_path)))
    cur = conn.cursor()
    cur.execute("DROP INDEX IF EXISTS refs_ord_keys_index")

    cur.execute(
        """
        UPDATE refs
        SET secondary_title='J Chem Theory Comput', pages='', url='https://www.ncbi.nlm.nih.gov/pubmed/28430426'
        WHERE id=9
        """
    )
    cur.execute(
        """
        UPDATE refs
        SET year='2015-12-17', secondary_title='Nat Methods', pages='177-83',
            url='https://www.ncbi.nlm.nih.gov/pubmed/26689263'
        WHERE id=11
        """
    )
    cur.execute(
        """
        UPDATE refs
        SET secondary_title='Infect Genet Evol 2020 83', volume='', number='', pages='',
            url='https://www.ncbi.nlm.nih.gov/pubmed/32438080'
        WHERE id=15
        """
    )
    cur.execute(
        """
        UPDATE refs
        SET secondary_title='Nature Methods', volume='', number='', pages='',
            url='https://www.nature.com/articles/s41592-020-0848-2.pdf'
        WHERE id=18
        """
    )
    cur.execute(
        """
        UPDATE refs
        SET secondary_title='J Phys Chem B 2018 122:21', pages='', url=''
        WHERE id=23
        """
    )
    cur.execute(
        """
        UPDATE refs
        SET secondary_title='PLoS One', pages='', url=''
        WHERE id=27
        """
    )
    cur.execute(
        """
        UPDATE refs
        SET secondary_title='J Texture Stud', pages='', url='https://www.ncbi.nlm.nih.gov/pubmed/32944957'
        WHERE id=57
        """
    )
    cur.execute(
        """
        UPDATE refs
        SET secondary_title='Nature Catalysis 2018 1:11', pages='', url=''
        WHERE id=1701
        """
    )

    rebuild_refs_ord_index(cur)
    conn.commit()
    conn.close()


def main():
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("tests/fixture_case")
    out_db = root / "Fixture EndNote Library.enl"
    out_data_dir = root / "Fixture EndNote Library.Data"

    if root.exists():
        shutil.rmtree(root)

    source_db = Path("/Users/yyy/Documents/My EndNote Library.enl")
    source_sdb = Path("/Users/yyy/Documents/My EndNote Library.Data/sdb/sdb.eni")

    copy_seed(source_db, source_sdb, out_db, out_data_dir)
    prune_library(out_db)
    prune_library(out_data_dir / "sdb" / "sdb.eni")
    compact_library(out_db)
    compact_library(out_data_dir / "sdb" / "sdb.eni")
    corrupt_fixture(out_db)
    shutil.copy2(out_db, out_data_dir / "sdb" / "sdb.eni")

    print(f"Created fixture at {root}")
    print(f"Database: {out_db}")
    print(f"Cache copy: {out_data_dir / 'sdb' / 'sdb.eni'}")
    print(f"Sample ids: {SAMPLE_IDS}")


if __name__ == "__main__":
    main()
