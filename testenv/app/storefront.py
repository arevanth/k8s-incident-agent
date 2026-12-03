"""shop storefront — the user-facing tier of the lab app.

Deliberately small and dependency-free (stdlib only) so it runs on a stock python image from a
ConfigMap. It behaves like a well-instrumented production service:
  * propagates upstream failures (502 on connect errors, 504 on timeouts) instead of hiding them
  * structured JSON logs, one line per request, with upstream error detail
  * Prometheus metrics on :9797 using the same names/labels as podinfo
    (http_request_duration_seconds{method,path,status}) so alert rules work across both tiers
  * health endpoints that do NOT depend on the backend (a dependency outage must not make
    Kubernetes restart or de-route the storefront)
"""
import json
import os
import socket
import sys
import threading
import time
import urllib.error
import urllib.request
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

BACKEND = os.environ.get("BACKEND_URL", "http://backend:9898")
TIMEOUT = float(os.environ.get("UPSTREAM_TIMEOUT_SECONDS", "3"))
VERSION = os.environ.get("APP_VERSION", "dev")
BUCKETS = (0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10)


class Metrics:
    def __init__(self):
        self._lock = threading.Lock()
        self._series = {}  # (method, path, status) -> [bucket_counts..., count, sum]

    def observe(self, method, path, status, seconds):
        key = (method, path, str(status))
        with self._lock:
            s = self._series.setdefault(key, [0] * len(BUCKETS) + [0, 0.0])
            for i, b in enumerate(BUCKETS):
                if seconds <= b:
                    s[i] += 1
            s[-2] += 1
            s[-1] += seconds

    def render(self):
        out = ["# TYPE http_request_duration_seconds histogram"]
        with self._lock:
            for (m, p, st), s in sorted(self._series.items()):
                lbl = f'method="{m}",path="{p}",status="{st}"'
                for i, b in enumerate(BUCKETS):
                    out.append(f'http_request_duration_seconds_bucket{{{lbl},le="{b}"}} {s[i]}')
                out.append(f'http_request_duration_seconds_bucket{{{lbl},le="+Inf"}} {s[-2]}')
                out.append(f"http_request_duration_seconds_count{{{lbl}}} {s[-2]}")
                out.append(f"http_request_duration_seconds_sum{{{lbl}}} {s[-1]}")
            out.append("# TYPE http_requests_total counter")
            totals = {}
            for (_, _, st), s in self._series.items():
                totals[st] = totals.get(st, 0) + s[-2]
            for st, n in sorted(totals.items()):
                out.append(f'http_requests_total{{status="{st}"}} {n}')
        return "\n".join(out) + "\n"


METRICS = Metrics()


def log(level, msg, **fields):
    rec = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime()) + "Z", "level": level,
           "msg": msg, "service": "storefront", "version": VERSION, **fields}
    print(json.dumps(rec), flush=True)


class UpstreamError(Exception):
    def __init__(self, status, kind, detail):
        super().__init__(detail)
        self.status, self.kind, self.detail = status, kind, detail


def call_backend(method, path, body=None, request_id=""):
    url = BACKEND + path
    req = urllib.request.Request(url, data=body, method=method,
                                 headers={"X-Request-ID": request_id, "Content-Type": "text/plain"})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            return resp.status, resp.read()
    except urllib.error.HTTPError as e:  # upstream answered with an error status
        raise UpstreamError(502, "upstream_http_error", f"{url} returned {e.code}")
    except (socket.timeout, TimeoutError) as e:
        raise UpstreamError(504, "upstream_timeout", f"{url} timed out after {TIMEOUT}s: {e}")
    except urllib.error.URLError as e:
        reason = e.reason
        if isinstance(reason, (socket.timeout, TimeoutError)):
            raise UpstreamError(504, "upstream_timeout", f"{url} timed out after {TIMEOUT}s")
        raise UpstreamError(502, "upstream_connect_error", f"{url}: {reason}")


class App(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def _send(self, status, payload, ctype="application/json"):
        body = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _handle(self, method):
        start = time.monotonic()
        rid = self.headers.get("X-Request-ID") or uuid.uuid4().hex[:16]
        route, status, fields = "other", 404, {}
        try:
            if self.path in ("/healthz", "/readyz"):
                route, status = self.path.strip("/"), 200
                self._send(200, {"status": "ok"})
            elif self.path == "/" and method == "GET":
                route = "root"
                _, data = call_backend("GET", "/version", request_id=rid)
                status = 200
                self._send(200, {"service": "storefront", "version": VERSION,
                                 "backend": json.loads(data or b"{}")})
            elif self.path == "/api/echo" and method == "POST":
                route = "api_echo"
                body = self.rfile.read(int(self.headers.get("Content-Length", 0) or 0))
                _, data = call_backend("POST", "/echo", body, request_id=rid)
                status = 200
                self._send(200, data, "text/plain")
            else:
                self._send(404, {"error": "not found"})
        except UpstreamError as e:
            status = e.status
            fields = {"error_kind": e.kind, "error": e.detail}
            self._send(status, {"error": e.kind, "request_id": rid})
        except Exception as e:  # noqa: BLE001 — last-resort guard, still observable
            status = 500
            fields = {"error_kind": "internal", "error": repr(e)}
            self._send(500, {"error": "internal", "request_id": rid})
        finally:
            dur = time.monotonic() - start
            METRICS.observe(method, route, status, dur)
            if route not in ("healthz", "readyz"):
                log("error" if status >= 500 else "info", "request", method=method, path=self.path,
                    route=route, status=status, duration_ms=round(dur * 1000, 1), request_id=rid,
                    **fields)

    def do_GET(self):
        self._handle("GET")

    def do_POST(self):
        self._handle("POST")

    def log_message(self, *args):
        pass


class MetricsHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        body = METRICS.render().encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; version=0.0.4")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


def main():
    port, mport = int(os.environ.get("PORT", "9898")), int(os.environ.get("METRICS_PORT", "9797"))
    metrics = ThreadingHTTPServer(("", mport), MetricsHandler)
    threading.Thread(target=metrics.serve_forever, daemon=True).start()
    log("info", "starting", port=port, metrics_port=mport, backend=BACKEND, timeout_s=TIMEOUT)
    try:
        ThreadingHTTPServer(("", port), App).serve_forever()
    except Exception as e:  # noqa: BLE001
        log("fatal", "server crashed", error=repr(e))
        sys.exit(1)


if __name__ == "__main__":
    main()
