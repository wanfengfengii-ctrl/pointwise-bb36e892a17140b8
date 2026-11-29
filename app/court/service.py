import argparse
import hmac
from contextlib import closing
from http.server import ThreadingHTTPServer

from app.court.receipts import get_result_receipt, get_start_receipt
from app.court.results import record_result
from app.court.starts import observed_starts, start_match
from app.court.store import court_transaction, initialize_court_schema, open_court_store
from app.court.tickets import apply_replacements, issue_ticket, load_ticket
from app.http import JsonHandler
from app.support import RuleError, identifier


def _required(record, error):
    if record is None:
        raise RuleError(error, 404)
    return record


class CourtHandler(JsonHandler):
    def route(self, method, path, data):
        if path.startswith('/internal/'):
            supplied = self.headers.get('X-Link-Key', '').encode('utf-8')
            if not hmac.compare_digest(supplied, self.server.link_key.encode('utf-8')):
                raise RuleError('link_key_required', 403)
        meet = identifier(data, 'meet')
        with closing(open_court_store(self.server.db_path)) as db:
            with court_transaction(db, write=method == 'POST'):
                if method == 'POST':
                    return 200, self._write(db, path, meet, data)
                return 200, self._read(db, path, meet, data)

    def _write(self, db, path, meet, data):
        if path == '/internal/tickets':
            return issue_ticket(db, meet, data)
        if path == '/internal/replacements':
            apply_replacements(db, meet, data)
            return observed_starts(db, meet)
        if path == '/start':
            return start_match(db, meet, data)
        if path == '/result':
            return record_result(db, meet, identifier(data, 'match'),
                                 identifier(data, 'start_receipt'), identifier(data, 'winner'))
        raise RuleError('route_not_found', 404)

    def _read(self, db, path, meet, data):
        if path == '/start/by-request':
            request = identifier(data, 'request_id')
            return _required(get_start_receipt(db, meet, request_id=request), 'start_not_found')
        match = identifier(data, 'match')
        if path == '/ticket':
            return _required(load_ticket(db, meet, match), 'ticket_not_found')
        if path == '/start':
            return _required(get_start_receipt(db, meet, match=match), 'start_not_found')
        if path == '/result':
            return _required(get_result_receipt(db, meet, match), 'result_not_found')
        if path == '/match':
            return {'ticket': load_ticket(db, meet, match),
                    'start': get_start_receipt(db, meet, match=match),
                    'result': get_result_receipt(db, meet, match)}
        raise RuleError('route_not_found', 404)


def serve_court(db_path, port, link_key):
    if not link_key:
        raise ValueError('link key must not be empty')
    with closing(open_court_store(db_path)) as db:
        initialize_court_schema(db)
    server = ThreadingHTTPServer(('127.0.0.1', port), CourtHandler)
    server.db_path = db_path
    server.link_key = link_key
    return server


def main():
    parser = argparse.ArgumentParser(description='溪桥四强赛裁判台')
    parser.add_argument('--db', required=True)
    parser.add_argument('--port', type=int, default=8766)
    parser.add_argument('--link-key', required=True)
    args = parser.parse_args()
    with serve_court(args.db, args.port, args.link_key) as server:
        server.serve_forever()


if __name__ == '__main__':
    main()
