import json
from dataclasses import dataclass

from app.support import encode


@dataclass(frozen=True)
class SeedSnapshot:
    meet: str
    snapshot: int
    order: tuple[str, ...]


def save_snapshot(db, meet, order):
    cursor = db.execute('INSERT INTO snapshots(meet, seed_order) VALUES (?, ?)',
                        (meet, encode(order)))
    return SeedSnapshot(meet, cursor.lastrowid, tuple(order))


def _from_row(meet, row):
    return SeedSnapshot(meet, row['id'], tuple(json.loads(row['seed_order'])))


def load_snapshot(db, meet, snapshot):
    row = db.execute('SELECT id, seed_order FROM snapshots WHERE meet=? AND id=?',
                     (meet, snapshot)).fetchone()
    return None if row is None else _from_row(meet, row)


def list_snapshots(db, meet):
    rows = db.execute('SELECT id, seed_order FROM snapshots WHERE meet=? ORDER BY id',
                      (meet,))
    return [_from_row(meet, row) for row in rows]
