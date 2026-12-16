#!/usr/bin/env python3
"""Read an approved OpenBao KV field into a private file; never print its value."""
import argparse
import getpass
import json
import os
from pathlib import Path
import ssl
import tempfile
import urllib.parse
import urllib.request

p = argparse.ArgumentParser()
p.add_argument('path', help='Path below the homelab KV mount, e.g. pihole/pihole-raspberry-admin')
p.add_argument('key')
p.add_argument('--output', type=Path, required=True)
p.add_argument('--username', default='admin')
p.add_argument('--ca-file', type=Path, default=Path(__file__).with_name('ca.crt'))
a = p.parse_args()
if '..' in a.path.split('/'):
    p.error('Parent path components are not allowed')
base = os.environ.get('BAO_ADDR', 'https://openbao.sackmann.local').rstrip('/')
if not base.startswith('https://'):
    p.error('HTTPS is required')
ctx = ssl.create_default_context(cafile=str(a.ca_file))
ctx.verify_flags |= ssl.VERIFY_X509_PARTIAL_CHAIN

def request(path, data=None, token=None):
    headers = {'Content-Type': 'application/json'}
    if token:
        headers['X-Vault-Token'] = token
    r = urllib.request.Request(base + '/v1/' + path, headers=headers,
        data=None if data is None else json.dumps(data).encode())
    with urllib.request.urlopen(r, context=ctx, timeout=20) as response:
        raw = response.read()
        return json.loads(raw) if raw else None

token = os.environ.get('BAO_TOKEN')
owned = not token
if owned:
    login = request('auth/userpass/login/' + urllib.parse.quote(a.username, safe=''),
        {'password': getpass.getpass('OpenBao password: ')})
    token = login['auth']['client_token']
try:
    value = request('homelab/data/' + urllib.parse.quote(a.path.strip('/'), safe='/'), token=token)['data']['data'][a.key]
    if not isinstance(value, str):
        raise SystemExit('Selected value is not a string')
    a.output.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode='w', dir=a.output.parent, delete=False) as stream:
        temp = Path(stream.name)
        os.fchmod(stream.fileno(), 0o600)
        stream.write(value + '\n')
    os.replace(temp, a.output)
    print('Secret saved to the requested private file; keep it outside Git.')
finally:
    if owned:
        request('auth/token/revoke-self', {}, token=token)
