import json
from dataclasses import dataclass

from app.support import RuleError, encode, identifier, pair_players


@dataclass(frozen=True)
class CourtTicket:
    meet: str
    match: str
    ticket: str
    players: tuple[str, str]
    stage: str
    origins: tuple[dict, ...]


def load_ticket(db, meet, match):
    row = db.execute('SELECT body FROM court_tickets WHERE meet=? AND match=?',
                     (meet, match)).fetchone()
    if row is None:
        return None
    data = json.loads(row['body'])
    data['players'] = tuple(data['players'])
    data['origins'] = tuple(data['origins'])
    return CourtTicket(**data)


def _origins(data, stage, players):
    origins = data.get('origins')
    if not isinstance(origins, list):
        raise RuleError('invalid_ticket_source', 400)
    if stage == 'semi' and not origins:
        return ()
    if stage != 'final' or len(origins) != 2:
        raise RuleError('invalid_ticket_source', 400)
    matches = set()
    for slot, winner, origin in zip(('left', 'right'), players, origins):
        if not isinstance(origin, dict) or origin.get('slot') != slot:
            raise RuleError('invalid_ticket_source', 400)
        if origin.get('winner') != winner:
            raise RuleError('invalid_ticket_source', 400)
        matches.add(identifier(origin, 'match'))
        identifier(origin, 'receipt')
    if len(matches) != 2:
        raise RuleError('invalid_ticket_source', 400)
    return tuple(origins)


def issue_ticket(db, meet, data):
    match = identifier(data, 'match')
    stage = identifier(data, 'stage')
    players = pair_players(data.get('players'))
    origins = _origins(data, stage, players)
    candidate = CourtTicket(meet, match, f'ticket-{match}', players, stage, origins)
    old = load_ticket(db, meet, match)
    if old is not None:
        if old != candidate:
            raise RuleError('ticket_identity_conflict')
        return old
    db.execute('INSERT INTO court_tickets(meet, match, body) VALUES (?, ?, ?)',
               (meet, match, encode(candidate)))
    return candidate


def is_ticket_retired(db, meet, match):
    row = db.execute('SELECT 1 FROM court_retirements WHERE meet=? AND match=?',
                     (meet, match)).fetchone()
    return row is not None


def apply_replacements(db, meet, data):
    retired = data.get('retired')
    if (not isinstance(retired, list)
            or any(not isinstance(match, str) or not match for match in retired)):
        raise RuleError('invalid_input', 400, 'retired must be a list of match ids')
    started = {row['match'] for row in
               db.execute('SELECT match FROM court_starts WHERE meet=?', (meet,))}
    if any(match in started for match in retired):
        return
    db.executemany('INSERT OR IGNORE INTO court_retirements(meet, match) VALUES (?, ?)',
                   [(meet, match) for match in retired])
