from app.entrants.eligibility import check_seed_order
from app.entrants.snapshots import save_snapshot


def freeze_seeds(db, meet, order):
    verified_order = check_seed_order(db, meet, order)
    return save_snapshot(db, meet, verified_order)
