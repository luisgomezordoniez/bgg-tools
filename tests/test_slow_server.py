"""get_xml against a real local HTTP server that drips its answer: every attempt
has an overall deadline (not only the read timeout, which restarts with every
byte), then up to 2 retries, then a clear BGGError."""
import os
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from bgg_api import BGGError, SLOW_TRIES, get_xml  # noqa: E402

BODY = b"<items>" + b" " * 200 + b"</items>"


class Handler(BaseHTTPRequestHandler):
    hits = {}
    fast_after = {}  # path -> serve normally from this hit on

    def log_message(self, *a):
        pass

    def do_GET(self):
        path = self.path.split("?")[0]
        n = Handler.hits[path] = Handler.hits.get(path, 0) + 1
        self.send_response(200)
        self.send_header("Content-Type", "text/xml")
        self.send_header("Content-Length", str(len(BODY)))
        self.end_headers()
        try:
            if path == "/fast" or n >= Handler.fast_after.get(path, 10 ** 9):
                self.wfile.write(BODY)
            elif path == "/drip":  # one byte every 50 ms: ~11 s for the whole body
                for b in BODY:
                    self.wfile.write(bytes([b]))
                    self.wfile.flush()
                    time.sleep(0.05)
            elif path == "/stall":  # headers, then nothing
                time.sleep(3)
        except (BrokenPipeError, ConnectionResetError):
            pass


@pytest.fixture
def server():
    Handler.hits, Handler.fast_after = {}, {}
    srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    srv.daemon_threads = True
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()
    srv.server_close()


def test_fast_answer(server):
    root = get_xml(f"{server}/fast", {"id": 1})
    assert root.tag == "items" and Handler.hits["/fast"] == 1


def test_dripping_server_hits_the_overall_deadline_then_retries_twice(server):
    sleeps = []
    t0 = time.monotonic()
    with pytest.raises(BGGError, match="too slow to answer drip: 3 tries") as err:
        get_xml(f"{server}/drip", {}, deadline=0.4, sleep=sleeps.append)
    took = time.monotonic() - t0
    assert Handler.hits["/drip"] == SLOW_TRIES == 3
    assert len(sleeps) == 2 and sleeps == sorted(sleeps)  # backoff between the tries
    assert took < 3  # 3 × (0.4 s + one 50 ms read), not 3 × 11 s
    assert "overloaded" in str(err.value)


def test_stalled_body_hits_the_read_timeout_and_is_retried(server):
    with pytest.raises(BGGError, match="too slow"):
        get_xml(f"{server}/stall", {}, timeout=(2, 0.3), deadline=5, sleep=lambda s: None)
    assert Handler.hits["/stall"] == 3


def test_slow_then_fast_succeeds(server):
    Handler.fast_after["/drip"] = 3  # the third try answers at once
    root = get_xml(f"{server}/drip", {}, deadline=0.3, sleep=lambda s: None)
    assert root.tag == "items" and Handler.hits["/drip"] == 3
