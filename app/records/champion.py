from dataclasses import dataclass

from app.records.readiness import ClosingEvidence
from app.support import RuleError


@dataclass(frozen=True)
class ChampionProvenance:
    winner: str
    final_match: str
    final_receipt: str
    final_slot: str
    semifinal_match: str
    semifinal_receipt: str


def derive_champion(evidence: ClosingEvidence):
    final = evidence.final
    if final is None or evidence.missing:
        raise RuleError('book_incomplete')
    final_result = next((match['result'] for match in evidence.matches
                         if match['result']['match'] == final.match), None)
    if final_result is None:
        raise RuleError('book_incomplete')
    winner = final_result['winner']
    source = next((origin for origin in final.origins if origin.winner == winner), None)
    if source is None:
        raise RuleError('champion_provenance_conflict')
    return ChampionProvenance(winner, final.match, final_result['receipt'], source.slot,
                              source.match, source.receipt)
