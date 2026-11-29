import json

from app.court.receipts import StartReceipt, get_start_receipt
from app.court.tickets import is_ticket_retired, load_ticket
from app.support import RuleError, encode, identifier, pair_players


def start_match(db, meet, data):
    request = identifier(data, 'request_id')
    match = identifier(data, 'match')
    token = identifier(data, 'ticket')
    existing = get_start_receipt(db, meet, request_id=request)
    if existing is not None:
        original = [existing.match, existing.ticket, list(existing.players)]
        if [match, token, data.get('players')] != original:
            raise RuleError('request_mismatch')
        return existing
    players = pair_players(data.get('players'))
    ticket = load_ticket(db, meet, match)
    if ticket is None:
        raise RuleError('ticket_not_found', 404)
    if ticket.ticket != token or ticket.players != players:
        raise RuleError('ticket_identity_conflict')
    if is_ticket_retired(db, meet, match):
        raise RuleError('ticket_retired')
    if get_start_receipt(db, meet, match=match) is not None:
        raise RuleError('already_started')
    receipt = StartReceipt(meet, match, request, token, players, f'start-{match}')
    db.execute('INSERT INTO court_starts(meet, match, request_id, body) VALUES (?, ?, ?, ?)',
               (meet, match, request, encode(receipt)))
    return receipt


def observed_starts(db, meet):
    rows = db.execute('SELECT body FROM court_starts WHERE meet=? ORDER BY match', (meet,))
    return {'starts': [json.loads(row['body']) for row in rows]}
