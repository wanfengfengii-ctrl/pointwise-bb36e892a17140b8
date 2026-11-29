import json
from dataclasses import dataclass

from app.records.champion import derive_champion
from app.records.readiness import check_close_readiness
from app.support import RuleError, encode, plain


@dataclass(frozen=True)
class MatchBook:
    meet: str
    book: str
    request_id: str
    receipt: str
    draw: dict
    final: dict
    matches: tuple[dict, ...]
    champion: dict


def load_sealed_book(db, meet, book):
    row = db.execute('SELECT body FROM books WHERE meet=? AND book=?', (meet, book)).fetchone()
    if row is None:
        return None
    return json.loads(row['body'])


def close_meet(db, meet, request_id, read_match):
    prior = db.execute('SELECT request_id, body FROM books WHERE meet=?', (meet,)).fetchone()
    if prior is not None:
        if prior['request_id'] != request_id:
            raise RuleError('already_sealed')
        return 200, json.loads(prior['body'])
    evidence = check_close_readiness(db, meet, read_match)
    if evidence.missing:
        return 202, {'state': 'waiting', 'missing': evidence.missing}
    book = MatchBook(meet, 'book-1', request_id, 'seal-book-1', plain(evidence.draw),
                     plain(evidence.final), evidence.matches, plain(derive_champion(evidence)))
    db.execute('INSERT INTO books(meet, book, request_id, body) VALUES (?, ?, ?, ?)',
               (meet, book.book, request_id, encode(book)))
    return 200, book
