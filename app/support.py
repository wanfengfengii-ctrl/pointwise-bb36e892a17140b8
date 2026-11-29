import json
import sqlite3
from contextlib import contextmanager
from dataclasses import asdict


class RuleError(Exception):
    def __init__(self, code, status=409, message=None):
        super().__init__(message or code)
        self.code = code
        self.status = status


def encode(value):
    return json.dumps(value, default=asdict, ensure_ascii=False, sort_keys=True,
                      separators=(',', ':'), allow_nan=False)


def plain(value):
    return json.loads(encode(value))


def identifier(data, field):
    value = data.get(field)
    if not isinstance(value, str) or not value or value != value.strip():
        raise RuleError('invalid_input', 400, f'{field} must be a nonempty string')
    return value


def pair_players(value):
    if not isinstance(value, (list, tuple)) or len(value) != 2:
        raise RuleError('invalid_pair', 400)
    first = identifier({'entrant': value[0]}, 'entrant')
    second = identifier({'entrant': value[1]}, 'entrant')
    if first == second:
        raise RuleError('invalid_pair', 400)
    return first, second


def open_database(path):
    db = sqlite3.connect(path, isolation_level=None, timeout=10)
    db.row_factory = sqlite3.Row
    db.execute('PRAGMA foreign_keys = ON')
    return db


@contextmanager
def atomic(db, *, write=True):
    db.execute('BEGIN IMMEDIATE' if write else 'BEGIN')
    try:
        yield
        db.commit()
    except BaseException:
        db.rollback()
        raise
