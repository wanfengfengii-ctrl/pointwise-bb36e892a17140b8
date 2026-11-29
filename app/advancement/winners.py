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
    issued_order = sorted(claims, key=lambda claim: claim.match)
    for slot, claim in zip(('left', 'right'), issued_order):
        result = accepted.get(claim.match)
        if result is None:
            missing.append(claim.match)
        else:
            slots.append(FinalSlot(slot, result.winner, result.match, result.receipt))
    return tuple(slots), missing
