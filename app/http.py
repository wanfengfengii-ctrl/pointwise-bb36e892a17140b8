import json
from http.client import HTTPException
from http.server import BaseHTTPRequestHandler
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlencode, urlsplit
from urllib.request import ProxyHandler, Request, build_opener

from app.support import RuleError, encode


class Unavailable(Exception):
    pass


def resource(path, **query):
    return path + '?' + urlencode(query)


def exchange(base, path, payload=None, *, key=None):
    headers = {'Accept': 'application/json'}
    body = None
    if payload is not None:
        headers['Content-Type'] = 'application/json'
        body = encode(payload).encode('utf-8')
    if key is not None:
        headers['X-Link-Key'] = key
    request = Request(base + path, data=body, headers=headers)
    opener = build_opener(ProxyHandler({}))
    try:
        try:
            response = opener.open(request, timeout=3)
        except HTTPError as error:
            response = error
        with response:
            value = json.loads(response.read())
            if not isinstance(value, dict):
                raise Unavailable('expected a JSON object')
            return response.status, value
    except (OSError, HTTPException, ValueError) as error:
        raise Unavailable(f'could not receive {path}') from error


def request_json(base, path, payload=None, *, key=None):
    status, value = exchange(base, path, payload, key=key)
    if status >= 500:
        raise Unavailable(f'upstream unavailable for {path}')
    if not 200 <= status < 300:
        raise RuleError(value.get('error', 'upstream_rejected'), status,
                        value.get('message'))
    return value


def _reject_constant(value):
    raise ValueError(f'invalid JSON constant {value}')


class JsonHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self._serve('GET')

    def do_POST(self):
        self._serve('POST')

    def log_message(self, format, *args):
        return

    def _parameters(self, method, target):
        if method == 'GET':
            values = parse_qs(target.query, keep_blank_values=True)
            if any(len(items) != 1 for items in values.values()):
                raise RuleError('invalid_query', 400)
            return {key: items[0] for key, items in values.items()}
        try:
            length = int(self.headers.get('Content-Length', '0'))
            if not 0 < length <= 65536:
                raise ValueError('invalid body length')
            data = json.loads(self.rfile.read(length), parse_constant=_reject_constant)
        except (ValueError, UnicodeError) as error:
            raise RuleError('invalid_json', 400) from error
        if not isinstance(data, dict):
            raise RuleError('invalid_json', 400, 'expected a JSON object')
        return data

    def _serve(self, method):
        try:
            try:
                target = urlsplit(self.path)
            except ValueError as error:
                raise RuleError('invalid_query', 400) from error
            data = self._parameters(method, target)
            status, response = self.route(method, target.path, data)
        except RuleError as error:
            status = error.status
            response = {'error': error.code, 'message': str(error)}
        except Unavailable:
            status = 503
            response = {'error': 'unavailable', 'message': 'peer response unavailable'}
        try:
            self._send(status, response)
        except (BrokenPipeError, ConnectionResetError):
            self.close_connection = True

    def _send(self, status, response):
        body = encode(response).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)
