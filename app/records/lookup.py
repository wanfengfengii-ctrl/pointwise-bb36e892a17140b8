from app.records.book import load_sealed_book
from app.support import RuleError


def _require_book(db, meet, book):
    saved = load_sealed_book(db, meet, book)
    if saved is None:
        raise RuleError('book_not_found', 404)
    return saved


def _record_read(db, meet, book, match=None):
    db.execute('INSERT INTO book_reads(meet, book, match) VALUES (?, ?, ?)', (meet, book, match))


def get_book(db, meet, book):
    saved = _require_book(db, meet, book)
    _record_read(db, meet, book)
    return saved


def get_book_match_receipt(db, meet, book, match):
    saved = _require_book(db, meet, book)
    for entry in saved['matches']:
        if entry['start']['match'] == match:
            _record_read(db, meet, book, match)
            return entry
    raise RuleError('book_match_not_found', 404)
