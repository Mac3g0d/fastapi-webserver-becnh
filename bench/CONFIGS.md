# Server configuration matrix

All configs: `127.0.0.1:8000`, exactly 2 workers, access log off, log level warning,
keep-alive on, listen backlog 16384 (kernel caps at `net.core.somaxconn`).
The runner prepends `taskset -c 0,1`. Smoke test: `python -m bench.smoke [--only NAME] [--port N]`
(all 16 PASS; `--port` rewrites the port in cmd, handy if 8000 is busy).

## Installed versions
python 3.13; fastapi 0.165.2, starlette 1.10.0, granian 2.8.10, rloop 0.5.0, uvicorn 0.56.0,
uvloop 0.23.0, httptools 0.9.0, h11 0.16.0, gunicorn 27.0.1 (+gunicorn-h1c 0.6.14 via `gunicorn[fast]`),
uvicorn-worker 0.4.0, a2wsgi 1.10.11, psutil 7.2.2, matplotlib 3.11.2.

## Configs

| name | interface | loop | command (from repo root) | notes |
|---|---|---|---|---|
| `granian-asgi-asyncio` | asgi | asyncio | `.venv/bin/granian --interface asgi --host 127.0.0.1 --port 8000 --workers 2 --backlog 16384 --http 1 --http1-keep-alive --no-access-log --log-level warning --loop asyncio app.main:app` | runtime-mode auto (mt), 1 runtime thread/worker, HTTP/1 only, backpressure default = backlog/workers |
| `granian-asgi-uvloop` | asgi | uvloop | `.venv/bin/granian --interface asgi --host 127.0.0.1 --port 8000 --workers 2 --backlog 16384 --http 1 --http1-keep-alive --no-access-log --log-level warning --loop uvloop app.main:app` | runtime-mode auto (mt), 1 runtime thread/worker, HTTP/1 only, backpressure default = backlog/workers |
| `granian-asgi-rloop` | asgi | rloop | `.venv/bin/granian --interface asgi --host 127.0.0.1 --port 8000 --workers 2 --backlog 16384 --http 1 --http1-keep-alive --no-access-log --log-level warning --loop rloop app.main:app` | runtime-mode auto (mt), 1 runtime thread/worker, HTTP/1 only, backpressure default = backlog/workers |
| `granian-wsgi` | wsgi | n/a | `.venv/bin/granian --interface wsgi --host 127.0.0.1 --port 8000 --workers 2 --backlog 16384 --http 1 --http1-keep-alive --no-access-log --log-level warning --blocking-threads 1000 app.wsgi:application` | a2wsgi; --blocking-threads 1000/worker (2000 total) so 1s sleep is not capped |
| `uvicorn-asgi-asyncio-h11` | asgi | asyncio | `.venv/bin/uvicorn --host 127.0.0.1 --port 8000 --workers 2 --backlog 16384 --no-access-log --log-level warning --no-server-header --no-date-header --loop asyncio --http h11 app.main:app` | http=h11; server/date headers disabled; default keep-alive 5s |
| `uvicorn-asgi-uvloop-httptools` | asgi | uvloop | `.venv/bin/uvicorn --host 127.0.0.1 --port 8000 --workers 2 --backlog 16384 --no-access-log --log-level warning --no-server-header --no-date-header --loop uvloop --http httptools app.main:app` | http=httptools; server/date headers disabled; default keep-alive 5s |
| `uvicorn-asgi-asyncio-httptools` | asgi | asyncio | `.venv/bin/uvicorn --host 127.0.0.1 --port 8000 --workers 2 --backlog 16384 --no-access-log --log-level warning --no-server-header --no-date-header --loop asyncio --http httptools app.main:app` | http=httptools; server/date headers disabled; default keep-alive 5s |
| `uvicorn-asgi-uvloop-h11` | asgi | uvloop | `.venv/bin/uvicorn --host 127.0.0.1 --port 8000 --workers 2 --backlog 16384 --no-access-log --log-level warning --no-server-header --no-date-header --loop uvloop --http h11 app.main:app` | http=h11; server/date headers disabled; default keep-alive 5s |
| `uvicorn-wsgi` | wsgi | asyncio | `.venv/bin/uvicorn --host 127.0.0.1 --port 8000 --workers 2 --backlog 16384 --no-access-log --log-level warning --no-server-header --no-date-header --interface wsgi --loop asyncio --http h11 app.wsgi:application` | DEPRECATED native WSGI middleware (still present in 0.56) wrapping a2wsgi; runs app in default thread pool executor => low concurrency |
| `gunicorn-wsgi-sync` | wsgi | asyncio | `.venv/bin/gunicorn --bind 127.0.0.1:8000 --workers 2 --backlog 16384 --keep-alive 5 --log-level warning --error-logfile - --timeout 120 -k sync app.wsgi:application` | a2wsgi; sync worker = 1 request at a time per worker (2 concurrent total); no keep-alive support in sync worker |
| `gunicorn-wsgi-gthread` | wsgi | asyncio | `.venv/bin/gunicorn --bind 127.0.0.1:8000 --workers 2 --backlog 16384 --keep-alive 5 --log-level warning --error-logfile - --timeout 120 -k gthread --threads 1000 --worker-connections 16384 app.wsgi:application` | a2wsgi; gthread with --threads 1000/worker (2000 total) |
| `gunicorn-wsgi-gthread-uvloop` | wsgi | uvloop | `BENCH_A2WSGI_LOOP=uvloop .venv/bin/gunicorn --bind 127.0.0.1:8000 --workers 2 --backlog 16384 --keep-alive 5 --log-level warning --error-logfile - --timeout 120 -k gthread --threads 1000 --worker-connections 16384 app.wsgi:application` | a2wsgi with uvloop policy (BENCH_A2WSGI_LOOP=uvloop); gthread --threads 1000 |
| `gunicorn-asgi-native-asyncio` | asgi | asyncio | `.venv/bin/gunicorn --bind 127.0.0.1:8000 --workers 2 --backlog 16384 --keep-alive 5 --log-level warning --error-logfile - --timeout 120 -k asgi --asgi-loop asyncio --http-parser fast --worker-connections 16384 app.main:app` | gunicorn>=25 native ASGI worker (-k asgi), --http-parser fast (gunicorn_h1c), --worker-connections 16384 |
| `gunicorn-asgi-native-uvloop` | asgi | uvloop | `.venv/bin/gunicorn --bind 127.0.0.1:8000 --workers 2 --backlog 16384 --keep-alive 5 --log-level warning --error-logfile - --timeout 120 -k asgi --asgi-loop uvloop --http-parser fast --worker-connections 16384 app.main:app` | gunicorn>=25 native ASGI worker (-k asgi), --http-parser fast (gunicorn_h1c), --worker-connections 16384 |
| `gunicorn-uvicorn-worker` | asgi | uvloop | `.venv/bin/gunicorn --bind 127.0.0.1:8000 --workers 2 --backlog 16384 --keep-alive 5 --log-level warning --error-logfile - --timeout 120 -k uvicorn_worker.UvicornWorker app.main:app` | uvicorn_worker.UvicornWorker (loop=auto -> uvloop, http=auto -> httptools) |
| `gunicorn-uvicorn-h11-worker` | asgi | asyncio | `.venv/bin/gunicorn --bind 127.0.0.1:8000 --workers 2 --backlog 16384 --keep-alive 5 --log-level warning --error-logfile - --timeout 120 -k uvicorn_worker.UvicornH11Worker app.main:app` | uvicorn_worker.UvicornH11Worker (asyncio + h11) |

## Gotchas

* **FastAPI is ASGI-only.** WSGI configs go through `a2wsgi.ASGIMiddleware`: one asyncio loop in a
  background thread per process; each request blocks a WSGI worker thread until the coroutine
  finishes. Concurrency = number of WSGI threads. Default loop is `asyncio.new_event_loop()`; the
  `*-uvloop` WSGI config sets `BENCH_A2WSGI_LOOP=uvloop` which installs the uvloop event-loop policy
  in `app/wsgi.py` (a2wsgi also accepts `loop=` for a user-managed running loop).
* **gunicorn sync**: 1 request at a time per worker, so max 2 concurrent requests; the 1s endpoint
  caps at ~2 req/s; no real keep-alive. 50x /sleep/250 smoke takes ~6.3s (expected).
* **gunicorn gthread**: `--threads 1000` per worker (2000 total). `--worker-connections` must be
  greater than `--threads` or gunicorn warns that keep-alive connections cannot be held, so it is set to 16384.
* **granian wsgi**: `--blocking-threads 1000` per worker; granian logs a harmless warning that this is
  "quite high"; `--backpressure` left at default (backlog/workers = 8192). Responses use chunked
  transfer-encoding.
* **granian**: `--http 1` forced (HTTP/1.1 only, like the other servers); runtime mode auto, 1 runtime
  thread per worker; `--loop` choices are auto|asyncio|rloop|uvloop|winloop (rloop needs the `rloop` package).
  `--no-access-log` is default-off anyway.
* **uvicorn wsgi**: `--interface wsgi` still exists in 0.56 but its native WSGI implementation is
  DEPRECATED (emits a deprecation warning, recommends a2wsgi). It runs the WSGI app in the default
  thread-pool executor (not configurable via CLI), so concurrency is limited (~min(32, cpus+4) threads/worker; 50x sleep/250 took ~1s).
  Kept as a config; we wrap a2wsgi inside it (double-bridged: ASGI->a2wsgi->WSGI->uvicorn middleware->ASGI).
* **uvicorn 0.56** also offers `--loop zuvloop` and `--http zttp` (optional extra packages, not
  installed, not benchmarked; no `rloop` option).
* **gunicorn >= 25 has a native ASGI worker** (`-k asgi`, `--asgi-loop auto|asyncio|uvloop`,
  `--worker-connections`, `--http-parser auto|fast|python`). `threads` is ignored by it. We use
  `--http-parser fast` (requires `gunicorn[fast]` -> gunicorn_h1c, picohttpparser) to be comparable with
  httptools/granian; `python` parser not benchmarked.
* **uvicorn-worker**: `UvicornWorker` = loop auto (uvloop) + http auto (httptools); `UvicornH11Worker` = asyncio + h11.
  gunicorn `--timeout 120` is set so busy workers during overload are not killed by the arbiter heartbeat.
* uvicorn configs add `--no-server-header --no-date-header` (less per-response work); gunicorn/granian
  cannot disable these, so keep that in mind when comparing raw req/s.
* Port 8000 can be held by another process (e.g. the runner); verify it is free before launching.
