"""Smoke-test every server config: python -m bench.smoke [--only NAME ...]"""
from __future__ import annotations

import argparse
import asyncio
import os
import signal
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from bench.configs import CONFIGS, HOST, PORT as CFG_PORT

ROOT = Path(__file__).resolve().parent.parent
PORT = CFG_PORT  # overridden by --port (rewrites the port inside each cmd)
BASE = f"http://{HOST}:{PORT}"


def port_free() -> bool:
    with socket.socket() as s:
        return s.connect_ex((HOST, PORT)) != 0


def fetch(path: str):
    t = time.perf_counter()
    with urllib.request.urlopen(BASE + path, timeout=15) as r:
        return r.status, r.read().decode(), time.perf_counter() - t


async def _one(path: str):
    r, w = await asyncio.open_connection(HOST, PORT)
    w.write(f"GET {path} HTTP/1.1\r\nHost: x\r\nConnection: close\r\n\r\n".encode())
    await w.drain()
    data = await r.read()
    w.close()
    head, _, body = data.partition(b"\r\n\r\n")
    if b"transfer-encoding: chunked" in head.lower():  # granian wsgi streams chunked
        body = body.split(b"\r\n")[1] if b"\r\n" in body else body
    return head.startswith(b"HTTP/1.1 200") and body == b"ok"


async def concurrent(n: int, path: str):
    t = time.perf_counter()
    res = await asyncio.gather(*[_one(path) for _ in range(n)], return_exceptions=True)
    return sum(r is True for r in res), time.perf_counter() - t


def stop(proc: subprocess.Popen):
    try:
        pgid = os.getpgid(proc.pid)
    except ProcessLookupError:
        return
    for sig, wait in ((signal.SIGTERM, 8), (signal.SIGKILL, 5)):
        try:
            os.killpg(pgid, sig)
        except ProcessLookupError:
            break
        try:
            proc.wait(wait)
        except subprocess.TimeoutExpired:
            continue
        break
    try:  # reap stragglers in the group
        os.killpg(pgid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    for _ in range(50):
        if port_free():
            return
        time.sleep(0.1)


def smoke(cfg: dict) -> tuple[bool, str]:
    if not port_free():
        return False, "port already in use"
    env = {**os.environ, **cfg.get("env", {})}
    log = open(f"/tmp/smoke-{cfg['name']}.log", "wb")
    cmd = [a.replace(str(CFG_PORT), str(PORT)) for a in cfg["cmd"]]
    proc = subprocess.Popen(cmd, cwd=ROOT, env=env, stdout=log, stderr=log,
                            start_new_session=True)
    try:
        deadline = time.time() + 20
        while True:
            if proc.poll() is not None:
                return False, f"server exited rc={proc.returncode} (see {log.name})"
            try:
                if fetch("/ok")[0] == 200:
                    break
            except Exception:
                pass
            if time.time() > deadline:
                return False, "startup timeout"
            time.sleep(0.2)
        notes = []
        for path, lo, hi in (("/ok", 0, 1), ("/sleep/250", 0.24, 0.6), ("/sleep/1000", 0.99, 1.6)):
            st, body, dt = fetch(path)
            if st != 200 or body != "ok":
                return False, f"{path}: status={st} body={body!r}"
            if not lo <= dt <= hi:
                return False, f"{path}: timing {dt:.3f}s outside [{lo},{hi}]"
            notes.append(f"{path}={dt*1000:.0f}ms")
        n_ok, dt = asyncio.run(concurrent(50, "/sleep/250"))
        notes.append(f"50x/sleep/250: {n_ok}/50 ok in {dt:.2f}s")
        if n_ok != 50:
            return False, "; ".join(notes)
        # concurrency check: 50 x 250ms serial would be 12.5s; 2-thread limit => ~6.5s
        if dt > 14:
            return False, "; ".join(notes) + " (too slow)"
        return True, "; ".join(notes)
    except Exception as e:
        return False, f"{type(e).__name__}: {e}"
    finally:
        stop(proc)
        log.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="*", help="config names to test")
    ap.add_argument("--port", type=int, default=CFG_PORT,
                    help="test on another port (rewritten in cmd) if 8000 is busy")
    args = ap.parse_args()
    global PORT, BASE
    PORT, BASE = args.port, f"http://{HOST}:{args.port}"
    cfgs = [c for c in CONFIGS if not args.only or c["name"] in args.only]
    rows, failed = [], 0
    for c in cfgs:
        ok, info = smoke(c)
        free = port_free()
        failed += (not ok) or (not free)
        rows.append((c["name"], "PASS" if ok else "FAIL", info + ("" if free else " [PORT NOT FREED]")))
        print(f"{rows[-1][1]}  {c['name']}  {info}", flush=True)
    w = max(len(r[0]) for r in rows)
    print("\n" + "-" * 100)
    for n, s, i in rows:
        print(f"{n:<{w}}  {s}  {i}")
    print(f"\n{len(rows) - failed}/{len(rows)} passed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
