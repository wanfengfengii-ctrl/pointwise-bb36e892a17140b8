from dataclasses import dataclass

from app.entrants.snapshots import SeedSnapshot


@dataclass(frozen=True)
class SeedPair:
    slot: str
    players: tuple[str, str]

    @property
    def identity(self):
        return frozenset(self.players)


def pair_semifinals(snapshot: SeedSnapshot):
    first, second, third, fourth = snapshot.order
    return SeedPair('left', (first, fourth)), SeedPair('right', (second, third))
