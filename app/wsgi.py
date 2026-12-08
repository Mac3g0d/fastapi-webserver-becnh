"""WSGI entrypoint for the FastAPI app.

FastAPI is ASGI-only, so WSGI servers (gunicorn sync/gthread, granian wsgi,
uvicorn --interface wsgi) run it through a2wsgi.ASGIMiddleware.

a2wsgi semantics (v1.10): on first request in each process it lazily starts ONE
asyncio event loop in a background daemon thread (re-created after fork, keyed
by pid). Every WSGI request calls run_coroutine_threadsafe() on that loop and
then BLOCKS the calling WSGI worker thread until the response is complete. So
concurrency is bounded by the number of WSGI threads, not by the event loop;
the loop thread is shared by all threads of a process (GIL contention).

Options of ASGIMiddleware(app, wait_time=None, loop=None):
  * loop: pass your own *running* event loop (e.g. a uvloop loop you run in
    your own thread). By default it uses asyncio.new_event_loop().
  * wait_time: max time to wait for the app after the response ended.
Since the default loop comes from asyncio.new_event_loop(), a uvloop loop can
be selected cheaply via the event loop policy; we do that when
BENCH_A2WSGI_LOOP=uvloop is set (used by the "-uvloop" WSGI configs).
"""
import asyncio
import os

import a2wsgi

from app.main import app

if os.environ.get("BENCH_A2WSGI_LOOP") == "uvloop":
    import uvloop

    asyncio.set_event_loop_policy(uvloop.EventLoopPolicy())

application = a2wsgi.ASGIMiddleware(app)
