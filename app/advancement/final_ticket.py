from dataclasses import dataclass

from app.advancement.final_draw import read_final_draw
from app.advancement.winners import FinalSlot
from app.support import RuleError


@dataclass(frozen=True)
class FinalTicketSource:
    meet: str
    match: str
    players: tuple[str, str]
    stage: str
    origins: tuple[FinalSlot, FinalSlot]


def issue_final_ticket_source(db, meet, match):
    final = read_final_draw(db, meet)
    if final is None or final.match != match:
        raise RuleError('official_match_not_found', 404)
    db.execute('INSERT OR IGNORE INTO final_issues(meet, match) VALUES (?, ?)', (meet, match))
    return FinalTicketSource(meet, match, final.players, 'final', final.origins)
