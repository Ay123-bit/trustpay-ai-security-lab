"""Inspect local lab audit events without printing credentials or case text."""
import argparse
import json
import sqlite3
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument('--db', default='trustpay.sqlite3')
args = parser.parse_args()
path = Path(args.db).resolve()
if not path.is_file():
    parser.error('Database not found. Start the lab first or provide --db.')
with sqlite3.connect(path.as_uri() + '?mode=ro', uri=True) as db:
    for (event,) in db.execute('SELECT event FROM audit ORDER BY id'):
        print(json.dumps(json.loads(event), indent=2))
