import json
import sqlite3
import unittest
from contextlib import closing
from http.server import ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Lock, Thread

from app.court.service import serve_court
from app.draw.service import serve_league
from app.http import JsonHandler, exchange, resource


OPENING = ['A', 'C', 'D', 'B']
SWAP = ['C', 'A', 'B', 'D']
REPLACEMENT = ['A', 'B', 'C', 'D']


class RelayHandler(JsonHandler):
    def route(self, method, path, data):
        with self.server.lock:
            upstream = self.server.upstream
            if not self.server.online:
                return 503, {'error': 'unavailable'}
            discard = (method, path) in self.server.discard
            self.server.discard.discard((method, path))
        response = exchange(upstream, self.path, data if method == 'POST' else None,
                            key=self.headers.get('X-Link-Key'))
        self.discard_response = discard
        return response

    def _send(self, status, response):
        if getattr(self, 'discard_response', False):
            self.close_connection = True
            return
        super()._send(status, response)


class Site:
    def __init__(self, folder):
        self.league_db = folder / 'league.sqlite'
        self.court_db = folder / 'court.sqlite'
        self.link_key = 'fixture-league-link'
        self.running = {}

    def _run(self, name, server):
        worker = Thread(target=server.serve_forever, kwargs={'poll_interval': 0.01},
                        name=f'test-{name}')
        worker.start()
        self.running[name] = (server, worker)

    def url(self, name):
        server, _ = self.running[name]
        return f'http://127.0.0.1:{server.server_port}'

    def start_court(self):
        self._run('court', serve_court(self.court_db, 0, self.link_key))
        if 'relay' in self.running:
            relay, _ = self.running['relay']
            with relay.lock:
                relay.upstream = self.url('court')

    def start_league(self):
        self._run('league', serve_league(self.league_db, 0, self.url('relay'), self.link_key))

    def start(self):
        self.start_court()
        relay = ThreadingHTTPServer(('127.0.0.1', 0), RelayHandler)
        relay.upstream = self.url('court')
        relay.online = True
        relay.discard = set()
        relay.lock = Lock()
        self._run('relay', relay)
        self.start_league()

    def stop(self, name):
        if name in self.running:
            server, worker = self.running.pop(name)
            server.shutdown()
            server.server_close()
            worker.join()

    def cleanup(self):
        for name in ('league', 'relay', 'court'):
            self.stop(name)

    def restart(self):
        self.stop('league')
        self.stop('court')
        self.start_court()
        self.start_league()

    def online(self, value):
        relay, _ = self.running['relay']
        with relay.lock:
            relay.online = value

    def discard_next(self, path):
        relay, _ = self.running['relay']
        with relay.lock:
            relay.discard.add(('POST', path))


def emit_scenario(case_id, given, expected, actual, downstream_expected, downstream_actual,
                  code_paths, oracle):
    evidence = {'case_id': case_id, 'input': given, 'expected': expected, 'actual': actual,
                'downstream_expected': downstream_expected, 'downstream_actual': downstream_actual,
                'code_paths': code_paths, 'oracle': oracle}
    print('POINTWISE_SCENARIO ' + json.dumps(evidence, ensure_ascii=False, sort_keys=True))


class LeagueCase(unittest.TestCase):
    meet = 'xq-weekend'

    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.site = Site(Path(directory.name))
        self.addCleanup(self.site.cleanup)
        self.site.start()
        self.league('/roster/initialize', {})

    def call(self, side, path, body=None, *, status=200, **query):
        if body is None:
            path = resource(path, meet=self.meet, **query)
        else:
            body = {'meet': self.meet, **body}
        code, result = exchange(self.site.url(side), path, body)
        self.assertEqual(code, status, (side, path, result))
        return result

    def league(self, path, body=None, *, status=200, **query):
        return self.call('league', path, body, status=status, **query)

    def court(self, path, body=None, *, status=200, **query):
        return self.call('court', path, body, status=status, **query)

    def open_draw(self, order=None):
        snapshot = self.league('/seed', {'order': OPENING if order is None else order})
        return self.league('/publish', {'snapshot': snapshot['snapshot']})

    def ticket(self, match):
        return self.league('/ticket', {'match': match})

    def semis(self):
        draw = self.open_draw()
        tickets = [self.ticket(claim['match']) for claim in draw['claims']]
        return draw, tickets

    def start_input(self, ticket, request_id=None):
        return {'request_id': request_id or 'request-' + ticket['match'],
                'match': ticket['match'], 'ticket': ticket['ticket'], 'players': ticket['players']}

    def start(self, ticket):
        return self.court('/start', self.start_input(ticket))

    def result(self, start, winner):
        return self.court('/result', {'match': start['match'], 'start_receipt': start['receipt'],
                                     'winner': winner})

    def correct(self, order, *, number='correction-1', status=200):
        return self.league('/correct', {'number': number, 'order': order}, status=status)

    def final_from_semis(self):
        draw, (ab, cd) = self.semis()
        results = [self.result(self.start(ab), 'A'), self.result(self.start(cd), 'C')]
        final = self.league('/final', {'receipts': results})
        return draw, final, results

    def count(self, side, table):
        allowed = {'league': {'books', 'book_reads', 'final_issues'},
                   'court': {'court_starts', 'court_results', 'court_tickets'}}
        if table not in allowed[side]:
            raise ValueError('unexpected test table')
        path = self.site.league_db if side == 'league' else self.site.court_db
        with closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True)) as db:
            return db.execute(f'SELECT count(*) FROM {table} WHERE meet=?', (self.meet,)).fetchone()[0]
