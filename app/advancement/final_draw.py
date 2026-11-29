import json
from dataclasses import dataclass

from app.advancement.intake import accept_semifinal_results
from app.advancement.winners import FinalSlot, place_winners
from app.draw.corrections import pending_correction
from app.draw.publication import require_draw
from app.support import encode


@dataclass(frozen=True)
class FinalDraw:
    meet: str
    match: str
    revision: int
    players: tuple[str, str]
    origins: tuple[FinalSlot, FinalSlot]


def read_final_draw(db, meet):
    row = db.execute('SELECT body FROM finals WHERE meet=?', (meet,)).fetchone()
    if row is None:
        return None
    data = json.loads(row['body'])
    data['players'] = tuple(data['players'])
    data['origins'] = tuple(FinalSlot(**origin) for origin in data['origins'])
    return FinalDraw(**data)


def get_or_create_final(db, meet, receipts, read_result):
    official = require_draw(db, meet)
    accepted = accept_semifinal_results(db, meet, official.claims, receipts, read_result)
    existing = read_final_draw(db, meet)
    if existing is not None:
        return 200, existing
    pending = pending_correction(db, meet)
    if pending is not None:
        return 202, {'state': 'pending', 'correction': pending}
    slots, missing = place_winners(official.claims, accepted)
    if missing:
        return 202, {'state': 'waiting', 'missing': missing}
    left, right = slots
    final = FinalDraw(meet, 'final-1', official.revision, (left.winner, right.winner), slots)
    db.execute('INSERT INTO finals(meet, match, body) VALUES (?, ?, ?)',
               (meet, final.match, encode(final)))
    return 200, final
