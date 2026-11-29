from dataclasses import dataclass

from app.advancement.final_draw import FinalDraw, read_final_draw
from app.draw.publication import OfficialDraw, require_draw
from app.support import RuleError, plain


@dataclass(frozen=True)
class ClosingEvidence:
    draw: OfficialDraw
    final: FinalDraw | None
    matches: tuple[dict, ...]
    missing: tuple[str, ...]


def _verify_facts(meet, match, players, stage, facts, origins):
    ticket, start, result = (facts.get(name) for name in ('ticket', 'start', 'result'))
    if not all(isinstance(record, dict) for record in (ticket, start, result)):
        raise RuleError('inconsistent_match_evidence')
    for record in (ticket, start, result):
        if (record.get('meet'), record.get('match'), record.get('players')) != (meet, match, players):
            raise RuleError('inconsistent_match_evidence')
    if (ticket.get('stage') != stage or ticket.get('origins') != origins
            or not ticket.get('ticket') or start.get('ticket') != ticket['ticket']
            or not start.get('receipt') or result.get('start_receipt') != start['receipt']
            or not result.get('receipt') or result.get('winner') not in players):
        raise RuleError('inconsistent_match_evidence')
    return {'ticket': ticket, 'start': start, 'result': result}


def check_close_readiness(db, meet, read_match):
    draw = require_draw(db, meet)
    final = read_final_draw(db, meet)
    if final is None:
        return ClosingEvidence(draw, None, (), ('final',))
    if final.revision != draw.revision:
        raise RuleError('final_revision_conflict')

    expected = [(claim.match, claim.ticket_players, 'semi') for claim in draw.claims]
    expected.append((final.match, final.players, 'final'))
    sources = {origin.match: origin for origin in final.origins}
    matches = []
    missing = []
    for match, players, stage in expected:
        facts = read_match(meet, match)
        if facts.get('start') is None or facts.get('result') is None:
            missing.append(match)
            continue
        origins = plain(final.origins) if stage == 'final' else []
        evidence = _verify_facts(meet, match, list(players), stage, facts, origins)
        if stage == 'semi':
            source = sources.get(match)
            result = evidence['result']
            if source is None or (source.winner, source.receipt) != (result['winner'], result['receipt']):
                raise RuleError('semifinal_provenance_conflict')
        matches.append(evidence)
    return ClosingEvidence(draw, final, tuple(matches), tuple(missing))
