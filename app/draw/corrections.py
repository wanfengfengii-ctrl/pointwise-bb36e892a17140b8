import json

from app.draw.claims import plan_revision_claims
from app.draw.pairing import pair_semifinals
from app.draw.publication import commit_draw_revision, require_draw
from app.draw.store import draw_transaction
from app.entrants.seeds import freeze_seeds
from app.entrants.snapshots import load_snapshot
from app.http import Unavailable
from app.support import RuleError, encode, plain


def _row(db, meet, number):
    return db.execute('SELECT * FROM corrections WHERE meet=? AND number=?',
                      (meet, number)).fetchone()


def pending_correction(db, meet):
    row = db.execute('SELECT number FROM corrections WHERE meet=? AND outcome IS NULL',
                     (meet,)).fetchone()
    return None if row is None else row['number']


def _pending(row):
    return {'meet': row['meet'], 'number': row['number'], 'state': 'pending',
            'base_revision': row['base_revision']}


def find_correction(db, meet, number):
    row = _row(db, meet, number)
    if row is None:
        raise RuleError('correction_not_found', 404)
    if row['outcome'] is None:
        return _pending(row)
    return json.loads(row['outcome'])


def _register(db, meet, number, order):
    previous = _row(db, meet, number)
    if previous is not None:
        if previous['seed_order'] != encode(order):
            raise RuleError('request_mismatch')
        return
    official = require_draw(db, meet)
    if pending_correction(db, meet) is not None:
        raise RuleError('correction_in_progress')
    if db.execute('SELECT 1 FROM finals WHERE meet=?', (meet,)).fetchone():
        raise RuleError('semifinals_closed')
    snapshot = freeze_seeds(db, meet, order)
    db.execute(
        'INSERT INTO corrections(meet, number, base_revision, snapshot, seed_order) '
        'VALUES (?, ?, ?, ?, ?)',
        (meet, number, official.revision, snapshot.snapshot, encode(snapshot.order)),
    )


def _read_blocking_starts(official, claims, read_starts):
    retained = {claim.match for claim in claims}
    replaced = [claim for claim in official.claims if claim.match not in retained]
    if not replaced:
        return []
    retired = [claim.match for claim in replaced]
    records = read_starts(official.meet, retired).get('starts')
    if not isinstance(records, list):
        raise Unavailable('court start list unavailable')
    by_match = {}
    for start in records:
        if (not isinstance(start, dict) or start.get('meet') != official.meet
                or not isinstance(start.get('match'), str)):
            raise Unavailable('court start list contains invalid records')
        by_match[start['match']] = start
    blocking = []
    for claim in replaced:
        start = by_match.get(claim.match)
        if start is not None:
            if start.get('players') != list(claim.ticket_players) or not start.get('receipt'):
                raise Unavailable('court start does not identify the original match')
            blocking.append(start)
    return blocking


def submit_correction(db, meet, number, order, read_starts):
    with draw_transaction(db):
        _register(db, meet, number, order)
    with draw_transaction(db):
        row = _row(db, meet, number)
        if row['outcome'] is not None:
            return json.loads(row['outcome'])
        official = require_draw(db, meet)
        if official.revision != row['base_revision']:
            raise RuleError('correction_base_changed')
        snapshot = load_snapshot(db, meet, row['snapshot'])
        revision = official.revision + 1
        claims = plan_revision_claims(revision, pair_semifinals(snapshot), official.claims)
        outcome = _pending(row)
        try:
            blocking = _read_blocking_starts(official, claims, read_starts)
        except Unavailable:
            return outcome
        if blocking:
            outcome.update(state='conflict', starts=blocking)
        else:
            draw = commit_draw_revision(db, snapshot, revision, claims)
            outcome.update(state='confirmed', draw=plain(draw))
        db.execute('UPDATE corrections SET outcome=? WHERE meet=? AND number=?',
                   (encode(outcome), meet, number))
        return outcome
