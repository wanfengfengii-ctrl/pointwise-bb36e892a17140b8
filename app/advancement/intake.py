import json
from dataclasses import dataclass

from app.support import RuleError, encode


@dataclass(frozen=True)
class AcceptedResult:
    match: str
    winner: str
    receipt: str
    recorded: dict


def read_accepted_results(db, meet):
    rows = db.execute('SELECT match, body FROM accepted_results WHERE meet=?', (meet,))
    accepted = {}
    for row in rows:
        recorded = json.loads(row['body'])
        accepted[row['match']] = AcceptedResult(row['match'], recorded['winner'],
                                                recorded['receipt'], recorded)
    return accepted


def _check_claim(meet, claims, submitted):
    if not isinstance(submitted, dict) or submitted.get('meet') != meet:
        raise RuleError('result_identity_conflict')
    match = submitted.get('match')
    claim = claims.get(match) if isinstance(match, str) else None
    if claim is None or submitted.get('players') != list(claim.ticket_players):
        raise RuleError('result_identity_conflict')
    if submitted.get('winner') not in claim.ticket_players:
        raise RuleError('result_identity_conflict')
    return match


def accept_semifinal_results(db, meet, claims, receipts, read_result):
    if not isinstance(receipts, list):
        raise RuleError('invalid_receipts', 400)
    by_match = {claim.match: claim for claim in claims}
    accepted = read_accepted_results(db, meet)
    additions = {}
    for submitted in receipts:
        match = _check_claim(meet, by_match, submitted)
        previous = accepted.get(match) or additions.get(match)
        if previous is not None:
            if previous.recorded != submitted:
                raise RuleError('result_identity_conflict')
            continue
        try:
            actual = read_result(meet, match)
        except RuleError as error:
            if error.status == 404:
                raise RuleError('result_identity_conflict') from error
            raise
        if actual != submitted:
            raise RuleError('result_identity_conflict')
        additions[match] = AcceptedResult(match, actual['winner'], actual['receipt'], actual)
    db.executemany('INSERT INTO accepted_results(meet, match, body) VALUES (?, ?, ?)',
                   [(meet, match, encode(result.recorded)) for match, result in additions.items()])
    accepted.update(additions)
    return accepted
