from app.support import atomic, open_database


def open_court_store(path):
    return open_database(path)


def initialize_court_schema(db):
    db.executescript('''
        BEGIN;
        CREATE TABLE IF NOT EXISTS court_tickets (
            meet TEXT NOT NULL,
            match TEXT NOT NULL,
            body TEXT NOT NULL,
            PRIMARY KEY (meet, match)
        );
        CREATE TABLE IF NOT EXISTS court_retirements (
            meet TEXT NOT NULL,
            match TEXT NOT NULL,
            PRIMARY KEY (meet, match)
        );
        CREATE TABLE IF NOT EXISTS court_starts (
            meet TEXT NOT NULL,
            match TEXT NOT NULL,
            request_id TEXT NOT NULL,
            body TEXT NOT NULL,
            PRIMARY KEY (meet, match),
            UNIQUE (meet, request_id),
            FOREIGN KEY (meet, match) REFERENCES court_tickets(meet, match)
        );
        CREATE TABLE IF NOT EXISTS court_results (
            meet TEXT NOT NULL,
            match TEXT NOT NULL,
            body TEXT NOT NULL,
            PRIMARY KEY (meet, match),
            FOREIGN KEY (meet, match) REFERENCES court_starts(meet, match)
        );
        COMMIT;
    ''')


def court_transaction(db, *, write=True):
    return atomic(db, write=write)
