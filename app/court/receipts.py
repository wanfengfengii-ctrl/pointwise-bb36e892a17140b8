import json
from dataclasses import dataclass


@dataclass(frozen=True)
class StartReceipt:
    meet: str
    match: str
    request_id: str
    ticket: str
    players: tuple[str, str]
    receipt: str


@dataclass(frozen=True)
class ResultReceipt:
    meet: str
    match: str
    players: tuple[str, str]
    start_receipt: str
    winner: str
    receipt: str


def _decode(row, receipt_type):
    if row is None:
        return None
    data = json.loads(row['body'])
    data['players'] = tuple(data['players'])
    return receipt_type(**data)


def get_start_receipt(db, meet, *, match=None, request_id=None):
    if (match is None) == (request_id is None):
        raise ValueError('provide exactly one start lookup key')
    if request_id is not None:
        row = db.execute('SELECT body FROM court_starts WHERE meet=? AND request_id=?',
                         (meet, request_id)).fetchone()
    else:
        row = db.execute('SELECT body FROM court_starts WHERE meet=? AND match=?',
                         (meet, match)).fetchone()
    return _decode(row, StartReceipt)


def get_result_receipt(db, meet, match):
    row = db.execute('SELECT body FROM court_results WHERE meet=? AND match=?',
                     (meet, match)).fetchone()
    return _decode(row, ResultReceipt)
