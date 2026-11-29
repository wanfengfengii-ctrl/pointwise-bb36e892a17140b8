import json
from dataclasses import dataclass
from pathlib import Path

from app.support import RuleError, identifier


@dataclass(frozen=True)
class Entrant:
    meet: str
    entrant: str
    name: str
    eligible: bool


SAMPLE = Path(__file__).resolve().parents[2] / 'samples' / 'roster.json'


def initialize_roster(db, meet):
    changed = db.execute('INSERT OR IGNORE INTO roster_initializations(meet) VALUES (?)',
                         (meet,)).rowcount
    if not changed:
        return {'meet': meet, 'initialized': False}
    roster = json.loads(SAMPLE.read_text(encoding='utf-8'))
    db.executemany(
        'INSERT INTO entrants(meet, entrant, name, eligible) VALUES (?, ?, ?, ?)',
        [(meet, item['entrant'], item['name'], item['eligible']) for item in roster],
    )
    return {'meet': meet, 'initialized': True}


def get_entrant(db, meet, entrant):
    row = db.execute('SELECT name, eligible FROM entrants WHERE meet=? AND entrant=?',
                     (meet, entrant)).fetchone()
    if row is None:
        return None
    return Entrant(meet, entrant, row['name'], bool(row['eligible']))


def require_entrant(db, meet, entrant):
    record = get_entrant(db, meet, entrant)
    if record is None:
        raise RuleError('entrant_not_found', 404)
    return record


def update_entrant(db, meet, data):
    entrant = identifier(data, 'entrant')
    old = require_entrant(db, meet, entrant)
    name = identifier(data, 'name') if 'name' in data else old.name
    eligible = data.get('eligible', old.eligible)
    if type(eligible) is not bool:
        raise RuleError('invalid_input', 400, 'eligible must be a boolean')
    db.execute('UPDATE entrants SET name=?, eligible=? WHERE meet=? AND entrant=?',
               (name, eligible, meet, entrant))
    return Entrant(meet, entrant, name, eligible)


def remove_entrant(db, meet, entrant):
    require_entrant(db, meet, entrant)
    db.execute('DELETE FROM entrants WHERE meet=? AND entrant=?', (meet, entrant))
    return {'meet': meet, 'removed': entrant}
