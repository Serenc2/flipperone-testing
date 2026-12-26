"""Local recovery tests for the finite TCP helper. No physical link is changed."""
from contextlib import contextmanager, nullcontext
import json
import secrets
import socket
import subprocess
import sys
from types import SimpleNamespace

import pytest

from fone_testing.platforms.linux.remote import network_link as agent
from tests.linux.networking.links.test_functional_links import assert_payload_exchange


pytestmark = pytest.mark.skipif(not sys.platform.startswith('linux'), reason='Linux loopback binding')
REPORT = SimpleNamespace(step=lambda title: nullcontext())


@contextmanager
def listener():
    request = dict(address='127.0.0.1', remote_address='127.0.0.1', interface='lo',
                   nonce=secrets.token_hex(16))
    with subprocess.Popen([sys.executable, agent.__file__, 'server', json.dumps(request)],
                          stdout=subprocess.PIPE, text=True) as proc:
        try:
            hello = json.loads(proc.stdout.readline())
            assert hello['status'] == 'listening', hello
            yield dict(request, port=hello['port']), proc
        finally:
            if proc.poll() is None:
                proc.kill()
            proc.wait(timeout=5)


def finish(proc, code):
    output, _ = proc.communicate(timeout=8)
    assert proc.returncode == code, output
    return json.loads(output)


def exchange():
    with listener() as (req, proc):
        client = agent.exchange(req)
        server = finish(proc, 0)
    result = dict(client=client, server=server, nonce=req['nonce'])
    assert_payload_exchange(result, REPORT, peer_hashes=True)
    return result


@pytest.mark.parametrize('phase', ['upload', 'acknowledgement'])
def test_fresh_exchange_after_interruption(phase):
    before = exchange()
    with listener() as (req, proc):
        with socket.create_connection(('127.0.0.1', req['port']), timeout=5) as client:
            upload = agent.payload(req['nonce'], 'up')
            if phase == 'upload':
                client.sendall(upload[:-1])
            else:
                client.sendall(upload)
                assert agent.receive(client, agent.SIZE) == agent.payload(req['nonce'], 'down')
                client.sendall(b'0' * 63)
            client.shutdown(socket.SHUT_WR)
        failure = finish(proc, 1)
        assert failure['status'] == 'failed'
        assert 'Truncated finite TCP payload' in failure['error']
    after = exchange()
    assert len({before['nonce'], req['nonce'], after['nonce']}) == 3
    for direction in ('upload_sha256', 'download_sha256'):
        assert before['server'][direction] != after['server'][direction]


def test_wrong_acknowledgement_cannot_pass_end_to_end():
    with listener() as (req, proc):
        with socket.create_connection(('127.0.0.1', req['port']), timeout=5) as stream:
            stream.sendall(agent.payload(req['nonce'], 'up'))
            assert agent.receive(stream, agent.SIZE) == agent.payload(req['nonce'], 'down')
            stream.sendall(b'0' * 64)
        server = finish(proc, 0)
    client = {key:value for key,value in server.items() if key != 'download_ack_sha256'}
    result = dict(client=client, server=server, nonce=req['nonce'])
    with pytest.raises(AssertionError):
        assert_payload_exchange(result, REPORT, peer_hashes=True)
