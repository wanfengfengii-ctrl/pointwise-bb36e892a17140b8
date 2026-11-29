from dataclasses import dataclass

from app.draw.claims import MatchClaim, list_revision_claims, plan_revision_claims
from app.draw.claims import save_revision_claims
from app.draw.pairing import pair_semifinals
from app.entrants.snapshots import load_snapshot
from app.support import RuleError


@dataclass(frozen=True)
class OfficialDraw:
    meet: str
    revision: int
    snapshot: int
    order: tuple[str, ...]
    claims: tuple[MatchClaim, ...]


def read_official_draw(db, meet):
    row = db.execute(
        'SELECT r.revision, r.snapshot FROM draw_heads h '
        'JOIN draw_revisions r ON r.meet=h.meet AND r.revision=h.revision '
        'WHERE h.meet=?', (meet,),
    ).fetchone()
    if row is None:
        return None
    snapshot = load_snapshot(db, meet, row['snapshot'])
    return OfficialDraw(meet, row['revision'], snapshot.snapshot, snapshot.order,
                        list_revision_claims(db, meet, row['revision']))


def require_draw(db, meet):
    draw = read_official_draw(db, meet)
    if draw is None:
        raise RuleError('draw_not_found', 404)
    return draw


def commit_draw_revision(db, snapshot, revision, claims):
    db.execute('INSERT INTO draw_revisions(meet, revision, snapshot) VALUES (?, ?, ?)',
               (snapshot.meet, revision, snapshot.snapshot))
    save_revision_claims(db, snapshot.meet, revision, claims)
    db.execute(
        'INSERT INTO draw_heads(meet, revision) VALUES (?, ?) '
        'ON CONFLICT(meet) DO UPDATE SET revision=excluded.revision',
        (snapshot.meet, revision),
    )
    return OfficialDraw(snapshot.meet, revision, snapshot.snapshot, snapshot.order, claims)


def publish_draw(db, meet, snapshot_number):
    snapshot = load_snapshot(db, meet, snapshot_number)
    if snapshot is None:
        raise RuleError('snapshot_not_found', 404)
    if read_official_draw(db, meet) is not None:
        raise RuleError('already_published')
    claims = plan_revision_claims(1, pair_semifinals(snapshot))
    return commit_draw_revision(db, snapshot, 1, claims)
