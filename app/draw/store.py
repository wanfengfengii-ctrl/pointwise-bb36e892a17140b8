from app.support import atomic, open_database


def open_draw_store(path):
    return open_database(path)


def initialize_draw_schema(db):
    db.executescript('''
        BEGIN;
        CREATE TABLE IF NOT EXISTS roster_initializations (
            meet TEXT PRIMARY KEY
        );
        CREATE TABLE IF NOT EXISTS entrants (
            meet TEXT NOT NULL REFERENCES roster_initializations(meet),
            entrant TEXT NOT NULL,
            name TEXT NOT NULL,
            eligible INTEGER NOT NULL CHECK (eligible IN (0, 1)),
            PRIMARY KEY (meet, entrant)
        );
        CREATE TABLE IF NOT EXISTS snapshots (
            id INTEGER PRIMARY KEY,
            meet TEXT NOT NULL,
            seed_order TEXT NOT NULL,
            UNIQUE (meet, id)
        );
        CREATE TABLE IF NOT EXISTS draw_revisions (
            meet TEXT NOT NULL,
            revision INTEGER NOT NULL,
            snapshot INTEGER NOT NULL,
            PRIMARY KEY (meet, revision),
            FOREIGN KEY (meet, snapshot) REFERENCES snapshots(meet, id)
        );
        CREATE TABLE IF NOT EXISTS draw_heads (
            meet TEXT PRIMARY KEY,
            revision INTEGER NOT NULL,
            FOREIGN KEY (meet, revision) REFERENCES draw_revisions(meet, revision)
        );
        CREATE TABLE IF NOT EXISTS claims (
            meet TEXT NOT NULL,
            revision INTEGER NOT NULL,
            slot TEXT NOT NULL CHECK (slot IN ('left', 'right')),
            match TEXT NOT NULL,
            players TEXT NOT NULL,
            ticket_players TEXT NOT NULL,
            PRIMARY KEY (meet, revision, slot),
            UNIQUE (meet, revision, match),
            FOREIGN KEY (meet, revision) REFERENCES draw_revisions(meet, revision)
        );
        CREATE TABLE IF NOT EXISTS corrections (
            meet TEXT NOT NULL,
            number TEXT NOT NULL,
            base_revision INTEGER NOT NULL,
            snapshot INTEGER NOT NULL,
            seed_order TEXT NOT NULL,
            outcome TEXT,
            PRIMARY KEY (meet, number),
            FOREIGN KEY (meet, base_revision) REFERENCES draw_revisions(meet, revision),
            FOREIGN KEY (meet, snapshot) REFERENCES snapshots(meet, id)
        );
        CREATE UNIQUE INDEX IF NOT EXISTS one_pending_correction
            ON corrections(meet) WHERE outcome IS NULL;
        CREATE TABLE IF NOT EXISTS accepted_results (
            meet TEXT NOT NULL,
            match TEXT NOT NULL,
            body TEXT NOT NULL,
            PRIMARY KEY (meet, match)
        );
        CREATE TABLE IF NOT EXISTS finals (
            meet TEXT PRIMARY KEY REFERENCES draw_heads(meet),
            match TEXT NOT NULL,
            body TEXT NOT NULL,
            UNIQUE (meet, match)
        );
        CREATE TABLE IF NOT EXISTS final_issues (
            meet TEXT PRIMARY KEY,
            match TEXT NOT NULL,
            FOREIGN KEY (meet, match) REFERENCES finals(meet, match)
        );
        CREATE TABLE IF NOT EXISTS books (
            meet TEXT PRIMARY KEY REFERENCES finals(meet),
            book TEXT NOT NULL,
            request_id TEXT NOT NULL,
            body TEXT NOT NULL,
            UNIQUE (meet, book)
        );
        CREATE TABLE IF NOT EXISTS book_reads (
            id INTEGER PRIMARY KEY,
            meet TEXT NOT NULL,
            book TEXT NOT NULL,
            match TEXT,
            FOREIGN KEY (meet, book) REFERENCES books(meet, book)
        );
        COMMIT;
    ''')


def draw_transaction(db, *, write=True):
    return atomic(db, write=write)
