"""Reset the database: drops all tables, recreates them, and loads sample data.

Usage:
    python init_db.py           # schema + seed data
    python init_db.py --empty   # schema only (no records)
"""
import sys

import db

if __name__ == "__main__":
    with_seed = "--empty" not in sys.argv
    db.init_db(with_seed=with_seed)
    print(f"Database ready at {db.DB_PATH} ({'with' if with_seed else 'without'} sample data).")
