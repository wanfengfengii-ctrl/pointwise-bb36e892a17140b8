import argparse
from contextlib import closing
from http.server import ThreadingHTTPServer
from urllib.parse import urlsplit

from app.advancement.final_draw import get_or_create_final, read_final_draw
from app.advancement.final_ticket import issue_final_ticket_source
from app.draw.corrections import find_correction, pending_correction, submit_correction
from app.draw.publication import publish_draw, require_draw
from app.draw.store import draw_transaction, initialize_draw_schema, open_draw_store
from app.entrants.roster import initialize_roster, remove_entrant, require_entrant, update_entrant
from app.entrants.seeds import freeze_seeds
from app.entrants.snapshots import list_snapshots
from app.http import JsonHandler, request_json, resource
from app.records.book import close_meet
from app.records.lookup import get_book, get_book_match_receipt
from app.support import RuleError, identifier


class LeagueHandler(JsonHandler):
    def route(self, method, path, data):
        meet = identifier(data, 'meet')
        with closing(open_draw_store(self.server.db_path)) as db:
            if method == 'POST' and path == '/correct':
                outcome = submit_correction(db, meet, identifier(data, 'number'),
                                            data.get('order'), self._observed_starts)
                status = {'pending': 202, 'conflict': 409, 'confirmed': 200}[outcome['state']]
                return status, outcome
            writes = method == 'POST' or path in ('/book', '/book/match')
            with draw_transaction(db, write=writes):
                if method == 'POST':
                    return self._write(db, path, meet, data)
                return 200, self._read(db, path, meet, data)

    def _court(self, path, body=None):
        return request_json(self.server.court_url, path, body, key=self.server.link_key)

    def _observed_starts(self, meet, retired):
        return self._court('/internal/replacements', {'meet': meet, 'retired': retired})

    def _read_result(self, meet, match):
        return self._court(resource('/result', meet=meet, match=match))

    def _read_match(self, meet, match):
        return self._court(resource('/match', meet=meet, match=match))

    def _ticket(self, db, meet, match):
        draw = require_draw(db, meet)
        claim = next((item for item in draw.claims if item.match == match), None)
        if claim is None:
            offer = issue_final_ticket_source(db, meet, match)
        else:
            if pending_correction(db, meet) is not None:
                raise RuleError('correction_in_progress')
            offer = {'meet': meet, 'match': match, 'players': claim.ticket_players,
                     'stage': 'semi', 'origins': []}
        return self._court('/internal/tickets', offer)

    def _write(self, db, path, meet, data):
        if path == '/roster/initialize':
            return 200, initialize_roster(db, meet)
        if path == '/roster/entrant':
            return 200, update_entrant(db, meet, data)
        if path == '/roster/remove':
            return 200, remove_entrant(db, meet, identifier(data, 'entrant'))
        if path == '/seed':
            return 200, freeze_seeds(db, meet, data.get('order'))
        if path == '/publish':
            snapshot = data.get('snapshot')
            if type(snapshot) is not int or not 0 < snapshot < 2**63:
                raise RuleError('invalid_snapshot', 400)
            return 200, publish_draw(db, meet, snapshot)
        if path == '/ticket':
            return 200, self._ticket(db, meet, identifier(data, 'match'))
        if path == '/final':
            return get_or_create_final(db, meet, data.get('receipts', []), self._read_result)
        if path == '/close':
            return close_meet(db, meet, identifier(data, 'request_id'), self._read_match)
        raise RuleError('route_not_found', 404)

    def _read(self, db, path, meet, data):
        if path == '/roster/entrant':
            return require_entrant(db, meet, identifier(data, 'entrant'))
        if path == '/seeds':
            return {'snapshots': list_snapshots(db, meet)}
        if path == '/draw':
            return require_draw(db, meet)
        if path == '/correction':
            return find_correction(db, meet, identifier(data, 'number'))
        if path == '/final':
            final = read_final_draw(db, meet)
            if final is None:
                raise RuleError('final_not_found', 404)
            return final
        if path == '/book':
            return get_book(db, meet, identifier(data, 'book'))
        if path == '/book/match':
            return get_book_match_receipt(db, meet, identifier(data, 'book'),
                                          identifier(data, 'match'))
        raise RuleError('route_not_found', 404)


def serve_league(db_path, port, court_url, link_key):
    endpoint = urlsplit(court_url)
    if (endpoint.scheme != 'http' or endpoint.hostname != '127.0.0.1' or not endpoint.port
            or endpoint.path not in ('', '/') or endpoint.query or endpoint.fragment
            or endpoint.username is not None):
        raise ValueError('court must be an HTTP loopback origin with a port')
    if not link_key:
        raise ValueError('link key must not be empty')
    with closing(open_draw_store(db_path)) as db:
        initialize_draw_schema(db)
    server = ThreadingHTTPServer(('127.0.0.1', port), LeagueHandler)
    server.db_path = db_path
    server.court_url = f'http://127.0.0.1:{endpoint.port}'
    server.link_key = link_key
    return server


def main():
    parser = argparse.ArgumentParser(description='溪桥四强赛联赛端')
    parser.add_argument('--db', required=True)
    parser.add_argument('--port', type=int, default=8765)
    parser.add_argument('--court', required=True)
    parser.add_argument('--link-key', required=True)
    args = parser.parse_args()
    with serve_league(args.db, args.port, args.court, args.link_key) as server:
        server.serve_forever()


if __name__ == '__main__':
    main()
