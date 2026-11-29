from app.entrants.roster import get_entrant
from app.support import RuleError


class SeedEligibilityError(RuleError):
    def __init__(self, message):
        super().__init__('invalid_seeds', 400, message)


def check_seed_order(db, meet, order):
    if not isinstance(order, (list, tuple)) or len(order) != 4:
        raise SeedEligibilityError('exactly four seed positions are required')
    seen = set()
    for position, entrant in enumerate(order, start=1):
        if not isinstance(entrant, str) or not entrant:
            raise SeedEligibilityError(f'position {position} needs an entrant id')
        if entrant in seen:
            raise SeedEligibilityError(f'duplicate entrant at position {position}')
        record = get_entrant(db, meet, entrant)
        if record is None or not record.eligible:
            raise SeedEligibilityError(f'no eligible entrant at position {position}')
        seen.add(entrant)
    return tuple(order)
