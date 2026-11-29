from dataclasses import dataclass


@dataclass(frozen=True)
class FinalSlot:
    slot: str
    winner: str
    match: str
    receipt: str


def place_winners(claims, accepted):
    slots = []
    missing = []
    for claim in sorted(claims, key=lambda claim: claim.slot):
        result = accepted.get(claim.match)
        if result is None:
            missing.append(claim.match)
        else:
            slots.append(FinalSlot(claim.slot, result.winner, result.match, result.receipt))
    return tuple(slots), missing
