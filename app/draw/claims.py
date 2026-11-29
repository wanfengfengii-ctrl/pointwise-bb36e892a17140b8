import json
from dataclasses import dataclass

from app.support import encode


@dataclass(frozen=True)
class MatchClaim:
    slot: str
    match: str
    players: tuple[str, str]
    ticket_players: tuple[str, str]

    @property
    def identity(self):
        return frozenset(self.players)


def allocate_match_number(revision, slot):
    return f'semi-{revision}-{slot}'


def plan_revision_claims(revision, pairs, previous=()):
    originals = {claim.identity: claim for claim in previous}
    claims = []
    for pair in pairs:
        original = originals.get(pair.identity)
        if original is None:
            match = allocate_match_number(revision, pair.slot)
            ticket_players = pair.players
        else:
            match = original.match
            ticket_players = original.ticket_players
        claims.append(MatchClaim(pair.slot, match, pair.players, ticket_players))
    return tuple(claims)


def save_revision_claims(db, meet, revision, claims):
    db.executemany(
        'INSERT INTO claims(meet, revision, slot, match, players, ticket_players) '
        'VALUES (?, ?, ?, ?, ?, ?)',
        [(meet, revision, claim.slot, claim.match, encode(claim.players),
          encode(claim.ticket_players)) for claim in claims],
    )


def list_revision_claims(db, meet, revision):
    rows = db.execute(
        'SELECT slot, match, players, ticket_players FROM claims '
        'WHERE meet=? AND revision=? ORDER BY slot', (meet, revision),
    )
    return tuple(MatchClaim(row['slot'], row['match'], tuple(json.loads(row['players'])),
                            tuple(json.loads(row['ticket_players']))) for row in rows)
