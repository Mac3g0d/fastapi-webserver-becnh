# Server configuration matrix

All configs: `127.0.0.1:8000`, exactly 2 workers, access log off, log level warning,
keep-alive on, listen backlog 16384 (kernel caps at `net.core.somaxconn`).
The runner prepends `taskset -c 0,1`. Smoke test: `python -m bench.smoke [--only NAME] [--port N]`
(all 14 PASS; `--port` rewrites the port in cmd, handy if 8000 is busy).

## Installed versions
python 3.13.18; k6 v1.4.2; fastapi 0.165.2, starlette 1.10.0, granian 2.8.10, rloop 0.5.0, uvicorn 0.56.0,
uvloop 0.23.0, httptools 0.9.0, h11 0.16.0, gunicorn 27.0.1 (+gunicorn-h1c 0.6.14 via `gunicorn[fast]`),
uvicorn-worker 0.4.0, zuvloop 0.0.22, zttp 0.0.36, psutil 7.2.2, matplotlib 3.11.2.

## Configs

| name | interface | loop | command (from repo root) | notes |
|---|---|---|---|---|
| `granian-asgi-asyncio` | asgi | asyncio | `.venv/bin/granian --interface asgi --host 127.0.0.1 --port 8000 --workers 2 --backlog 16384 --http 1 --http1-keep-alive --no-access-log --log-level warning --loop asyncio app.main:app` | runtime-mode auto (mt), 1 runtime thread/worker, HTTP/1 only, backpressure default = backlog/workers |
| `granian-asgi-uvloop` | asgi | uvloop | `.venv/bin/granian --interface asgi --host 127.0.0.1 --port 8000 --workers 2 --backlog 16384 --http 1 --http1-keep-alive --no-access-log --log-level warning --loop uvloop app.main:app` | runtime-mode auto (mt), 1 runtime thread/worker, HTTP/1 only, backpressure default = backlog/workers |
| `granian-asgi-rloop` | asgi | rloop | `.venv/bin/granian --interface asgi --host 127.0.0.1 --port 8000 --workers 2 --backlog 16384 --http 1 --http1-keep-alive --no-access-log --log-level warning --loop rloop app.main:app` | runtime-mode auto (mt), 1 runtime thread/worker, HTTP/1 only, backpressure default = backlog/workers |
| `uvicorn-asgi-asyncio-h11` | asgi | asyncio | `.venv/bin/uvicorn --host 127.0.0.1 --port 8000 --workers 2 --backlog 16384 --no-access-log --log-level warning --no-server-header --no-date-header --loop asyncio --http h11 app.main:app` | http=h11; server/date headers disabled; default keep-alive 5s |
| `uvicorn-asgi-uvloop-httptools` | asgi | uvloop | `.venv/bin/uvicorn --host 127.0.0.1 --port 8000 --workers 2 --backlog 16384 --no-access-log --log-level warning --no-server-header --no-date-header --loop uvloop --http httptools app.main:app` | http=httptools; server/date headers disabled; default keep-alive 5s |
| `uvicorn-asgi-asyncio-httptools` | asgi | asyncio | `.venv/bin/uvicorn --host 127.0.0.1 --port 8000 --workers 2 --backlog 16384 --no-access-log --log-level warning --no-server-header --no-date-header --loop asyncio --http httptools app.main:app` | http=httptools; server/date headers disabled; default keep-alive 5s |
| `uvicorn-asgi-uvloop-h11` | asgi | uvloop | `.venv/bin/uvicorn --host 127.0.0.1 --port 8000 --workers 2 --backlog 16384 --no-access-log --log-level warning --no-server-header --no-date-header --loop uvloop --http h11 app.main:app` | http=h11; server/date headers disabled; default keep-alive 5s |
| `uvicorn-asgi-zuvloop-httptools` | asgi | zuvloop | `.venv/bin/uvicorn --host 127.0.0.1 --port 8000 --workers 2 --backlog 16384 --no-access-log --log-level warning --no-server-header --no-date-header --loop zuvloop --http httptools app.main:app` | http=httptools; server/date headers disabled; default keep-alive 5s |
| `uvicorn-asgi-uvloop-zttp` | asgi | uvloop | `.venv/bin/uvicorn --host 127.0.0.1 --port 8000 --workers 2 --backlog 16384 --no-access-log --log-level warning --no-server-header --no-date-header --loop uvloop --http zttp app.main:app` | http=zttp; server/date headers disabled; default keep-alive 5s |
| `uvicorn-asgi-zuvloop-zttp` | asgi | zuvloop | `.venv/bin/uvicorn --host 127.0.0.1 --port 8000 --workers 2 --backlog 16384 --no-access-log --log-level warning --no-server-header --no-date-header --loop zuvloop --http zttp app.main:app` | http=zttp; server/date headers disabled; default keep-alive 5s |
| `gunicorn-asgi-native-asyncio` | asgi | asyncio | `.venv/bin/gunicorn --bind 127.0.0.1:8000 --workers 2 --backlog 16384 --keep-alive 5 --log-level warning --error-logfile - --timeout 120 -k asgi --asgi-loop asyncio --http-parser fast --worker-connections 16384 app.main:app` | gunicorn>=25 native ASGI worker (-k asgi), --http-parser fast (gunicorn_h1c), --worker-connections 16384 |
| `gunicorn-asgi-native-uvloop` | asgi | uvloop | `.venv/bin/gunicorn --bind 127.0.0.1:8000 --workers 2 --backlog 16384 --keep-alive 5 --log-level warning --error-logfile - --timeout 120 -k asgi --asgi-loop uvloop --http-parser fast --worker-connections 16384 app.main:app` | gunicorn>=25 native ASGI worker (-k asgi), --http-parser fast (gunicorn_h1c), --worker-connections 16384 |
| `gunicorn-uvicorn-worker` | asgi | uvloop | `.venv/bin/gunicorn --bind 127.0.0.1:8000 --workers 2 --backlog 16384 --keep-alive 5 --log-level warning --error-logfile - --timeout 120 -k uvicorn_worker.UvicornWorker app.main:app` | uvicorn_worker.UvicornWorker (loop=auto -> uvloop, http=auto -> httptools) |
| `gunicorn-uvicorn-h11-worker` | asgi | asyncio | `.venv/bin/gunicorn --bind 127.0.0.1:8000 --workers 2 --backlog 16384 --keep-alive 5 --log-level warning --error-logfile - --timeout 120 -k uvicorn_worker.UvicornH11Worker app.main:app` | uvicorn_worker.UvicornH11Worker (asyncio + h11) |

## Gotchas

* **granian**: `--http 1` forced (HTTP/1.1 only, like the other servers); runtime mode auto, 1 runtime
  thread per worker; `--loop` choices are auto|asyncio|rloop|uvloop|winloop (rloop needs the `rloop` package).
  `--no-access-log` is default-off anyway.
* **uvicorn 0.56** configs also use the optional backends `--loop zuvloop` and `--http zttp`
  (packages `zuvloop`, `zttp`; both benchmarked: zuvloop+httptools, uvloop+zttp, zuvloop+zttp). No `rloop` option in uvicorn.
* **WSGI** is out of scope: FastAPI is ASGI-only, a WSGI run would need an a2wsgi bridge and measure the bridge.
* **gunicorn >= 25 has a native ASGI worker** (`-k asgi`, `--asgi-loop auto|asyncio|uvloop`,
  `--worker-connections`, `--http-parser auto|fast|python`). `threads` is ignored by it. We use
  `--http-parser fast` (requires `gunicorn[fast]` -> gunicorn_h1c, picohttpparser) to be comparable with
  httptools/granian; `python` parser not benchmarked.
* **uvicorn-worker**: `UvicornWorker` = loop auto (uvloop) + http auto (httptools); `UvicornH11Worker` = asyncio + h11.
  gunicorn `--timeout 120` is set so busy workers during overload are not killed by the arbiter heartbeat.
* uvicorn configs add `--no-server-header --no-date-header` (less per-response work); gunicorn/granian
  cannot disable these, so keep that in mind when comparing raw req/s.
* Port 8000 can be held by another process (e.g. the runner); verify it is free before launching.
