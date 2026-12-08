"""Server configuration matrix.

Every config binds 127.0.0.1:8000, uses exactly 2 workers/processes, has access
logs disabled, log level warning, keep-alive on and a large listen backlog.
`cmd` is an argv run from the repo root; the runner prepends `taskset -c 0,1`.

Only ASGI configs are benchmarked (FastAPI is ASGI-native; WSGI variants via
a2wsgi were dropped from scope).
  * gunicorn asgi native: --worker-connections 16384 per worker
"""
from __future__ import annotations

HOST, PORT, WORKERS, BACKLOG = "127.0.0.1", 8000, 2, 16384
BIN = ".venv/bin"
_BIND = f"{HOST}:{PORT}"

CONFIGS: list[dict] = []


def _add(name, server, interface, loop, notes, cmd, env=None):
    CONFIGS.append(dict(name=name, server=server, interface=interface, loop=loop,
                        notes=notes, cmd=cmd, env=env or {}))


# ---------------------------------------------------------------- granian
def _granian(interface, target, extra):
    return [f"{BIN}/granian", "--interface", interface, "--host", HOST, "--port", str(PORT),
            "--workers", str(WORKERS), "--backlog", str(BACKLOG), "--http", "1",
            "--http1-keep-alive", "--no-access-log", "--log-level", "warning", *extra, target]


for _loop in ("asyncio", "uvloop", "rloop"):
    _add(f"granian-asgi-{_loop}", "granian", "asgi", _loop,
         "runtime-mode auto (mt), 1 runtime thread/worker, HTTP/1 only, "
         "backpressure default = backlog/workers",
         _granian("asgi", "app.main:app", ["--loop", _loop]))

# ---------------------------------------------------------------- uvicorn
def _uvicorn(extra, target="app.main:app"):
    return [f"{BIN}/uvicorn", "--host", HOST, "--port", str(PORT), "--workers", str(WORKERS),
            "--backlog", str(BACKLOG), "--no-access-log", "--log-level", "warning",
            "--no-server-header", "--no-date-header", *extra, target]


for _loop, _http in (("asyncio", "h11"), ("uvloop", "httptools"),
                     ("asyncio", "httptools"), ("uvloop", "h11"),
                     # uvicorn 0.56 optional backends (pip install zuvloop zttp)
                     ("zuvloop", "httptools"), ("uvloop", "zttp"), ("zuvloop", "zttp")):
    _add(f"uvicorn-asgi-{_loop}-{_http}", "uvicorn", "asgi", _loop,
         f"http={_http}; server/date headers disabled; default keep-alive 5s",
         _uvicorn(["--loop", _loop, "--http", _http]))

# --------------------------------------------------------------- gunicorn
def _gunicorn(extra, target):
    return [f"{BIN}/gunicorn", "--bind", _BIND, "--workers", str(WORKERS),
            "--backlog", str(BACKLOG), "--keep-alive", "5", "--log-level", "warning",
            "--error-logfile", "-", "--timeout", "120", *extra, target]


for _loop in ("asyncio", "uvloop"):
    _add(f"gunicorn-asgi-native-{_loop}", "gunicorn", "asgi", _loop,
         "gunicorn>=25 native ASGI worker (-k asgi), --http-parser fast (gunicorn_h1c), "
         f"--worker-connections {BACKLOG}",
         _gunicorn(["-k", "asgi", "--asgi-loop", _loop, "--http-parser", "fast",
                    "--worker-connections", str(BACKLOG)], "app.main:app"))

_add("gunicorn-uvicorn-worker", "gunicorn", "asgi", "uvloop",
     "uvicorn_worker.UvicornWorker (loop=auto -> uvloop, http=auto -> httptools)",
     _gunicorn(["-k", "uvicorn_worker.UvicornWorker"], "app.main:app"))
_add("gunicorn-uvicorn-h11-worker", "gunicorn", "asgi", "asyncio",
     "uvicorn_worker.UvicornH11Worker (asyncio + h11)",
     _gunicorn(["-k", "uvicorn_worker.UvicornH11Worker"], "app.main:app"))


def get(name: str) -> dict:
    for c in CONFIGS:
        if c["name"] == name:
            return c
    raise KeyError(name)
