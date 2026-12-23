"""Smoke-test a staged backend on an ephemeral loopback port, without account data."""
import http.client
import json
import logging
import os
import secrets
from pathlib import Path
import sys
import tempfile
from threading import Thread

from werkzeug.serving import make_server


def main():
    backend = Path(sys.argv[1]).resolve(strict=True)
    token = secrets.token_hex(32) if sys.argv[2:] == ['--desktop'] else None
    os.environ.pop('ARIA_LOCAL_SESSION', None)
    if token:
        os.environ['ARIA_LOCAL_SESSION'] = token
    with tempfile.TemporaryDirectory(prefix='aria-backend-') as directory:
        runtime = Path(directory)
        os.environ.update(
            HOST='127.0.0.1', PORT='0', RUNTIME_DIR=str(runtime),
            DOWNLOADS_DIR=str(runtime / 'downloads'), LOG_FILE=str(runtime / 'backend.log'),
            COOKIE_FILE=str(runtime / 'no-account.txt'),
        )
        os.chdir(backend)
        sys.path.insert(0, str(backend))
        try:
            from main import app, config

            with make_server('127.0.0.1', 0, app) as server:
                config.port = server.server_port  # Assignment performed by the test listener.
                worker = Thread(target=server.serve_forever, daemon=True)
                worker.start()
                client = http.client.HTTPConnection('127.0.0.1', server.server_port, timeout=5)
                try:
                    headers = {'X-Aria-Local-Session': token} if token else {}
                    if token:
                        for invalid, expected in [
                            ({}, 403),
                            ({'X-Aria-Local-Session': secrets.token_hex(32)}, 403),
                            ({**headers, 'Origin': 'https://example.test'}, 403),
                            ({**headers, 'Host': 'example.test'}, 400),
                        ]:
                            client.request('GET', '/health', headers=invalid)
                            denied = client.getresponse()
                            if denied.status != expected or denied.getheader('Access-Control-Allow-Origin'):
                                raise RuntimeError('Desktop backend exposed an unauthenticated or cross-origin response')
                            denied.read()
                    client.request('GET', '/health?probe=ready', headers=headers)
                    response = client.getresponse()
                    payload = json.load(response)
                    if response.status != 200 or payload.get('success') is not True or payload.get('data', {}).get('service') != 'running':
                        raise RuntimeError('Python backend did not return its readiness contract')
                    client.request('GET', '/', headers=headers)
                    response = client.getresponse()
                    if response.status != 200 or not response.getheader('Content-Type', '').startswith('text/html'):
                        raise RuntimeError('Staged backend template is absent or cannot be rendered')
                    response.read()
                finally:
                    client.close()
                    server.shutdown()
                    worker.join(timeout=5)
        finally:
            logging.shutdown()
    mode = 'desktop-authenticated' if token else 'standalone'
    print(f'PASS: staged {mode} Python backend readiness and template over ephemeral loopback (not an installed-package test)')


if __name__ == '__main__':
    main()
