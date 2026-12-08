#!/usr/bin/env python3
"""Benchmark runner: start each server config pinned to CPUs 0,1, drive it with k6 on CPUs 2,3.

Usage:
  python bench/run.py [--only a,b] [--scenarios sequential,mixed] [--duration 30s]
                      [--rate 10000] [--rate-each 3000] [--cooldown 10] [--out results/raw]
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import platform
import resource
import signal
import socket
import subprocess
import sys
import threading
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import psutil

ROOT = Path(__file__).resolve().parent.parent
K6 = ROOT / "tools" / "k6"
HOST, PORT = "127.0.0.1", 8000
SERVER_CPUS = "0,1"
K6_CPUS = "2,3"
ENDPOINTS = {"ok": "/ok", "sleep_250": "/sleep/250", "sleep_1000": "/sleep/1000"}
SAMPLE_INTERVAL = 0.5


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def log(msg: str) -> None:
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)


def duration_seconds(d: str) -> float:
    d = d.strip()
    mult = {"ms": 0.001, "s": 1, "m": 60, "h": 3600}
    for suf in ("ms", "s", "m", "h"):
        if d.endswith(suf):
            return float(d[: -len(suf)]) * mult[suf]
    return float(d)


# ---------------------------------------------------------------- system limits
def check_limits() -> dict:
    soft, hard = resource.getrlimit(resource.RLIMIT_NOFILE)
    target = hard if hard != resource.RLIM_INFINITY else 1048576
    try:
        resource.setrlimit(resource.RLIMIT_NOFILE, (target, hard))
    except (ValueError, OSError) as e:
        log(f"WARNING: could not raise RLIMIT_NOFILE: {e}")
    new_soft, _ = resource.getrlimit(resource.RLIMIT_NOFILE)
    info = {"nofile_soft_before": soft, "nofile_soft": new_soft, "nofile_hard": hard}

    def rd(p):
        try:
            return Path(p).read_text().strip()
        except OSError:
            return None

    info["somaxconn"] = rd("/proc/sys/net/core/somaxconn")
    info["tcp_max_syn_backlog"] = rd("/proc/sys/net/ipv4/tcp_max_syn_backlog")
    info["ip_local_port_range"] = rd("/proc/sys/net/ipv4/ip_local_port_range")
    log(f"limits: nofile soft {soft} -> {new_soft} (hard {hard}); somaxconn={info['somaxconn']}; "
        f"port range={info['ip_local_port_range']}")
    if new_soft < 65536:
        log(f"WARNING: RLIMIT_NOFILE={new_soft} < 65536; high-concurrency runs (12k+ conns) may fail. "
            f"Raise the hard limit (ulimit -Hn / /etc/security/limits.conf / systemd LimitNOFILE).")
    try:
        if int(info["somaxconn"] or 0) < 4096:
            log("WARNING: net.core.somaxconn < 4096; listen backlog may be capped "
                "(fix: sudo sysctl -w net.core.somaxconn=65535).")
    except ValueError:
        pass
    return info


def versions() -> dict:
    from importlib import metadata

    v = {"python": platform.python_version(), "platform": platform.platform(), "cpus": os.cpu_count()}
    for pkg in ("fastapi", "starlette", "uvicorn", "granian", "gunicorn", "uvloop", "winloop", "httptools",
                "h11", "zuvloop", "zttp", "rloop", "uvicorn-worker", "orjson", "psutil"):
        try:
            v[pkg] = metadata.version(pkg)
        except metadata.PackageNotFoundError:
            pass
    try:
        v["k6"] = subprocess.run([str(K6), "version"], capture_output=True, text=True).stdout.strip()
    except OSError:
        v["k6"] = None
    try:
        for line in Path("/proc/cpuinfo").read_text().splitlines():
            if line.startswith("model name"):
                v["cpu_model"] = line.split(":", 1)[1].strip()
                break
    except OSError:
        pass
    return v


# ---------------------------------------------------------------- server mgmt
def port_in_use() -> bool:
    with socket.socket() as s:
        s.settimeout(0.5)
        return s.connect_ex((HOST, PORT)) == 0


def wait_port_free(timeout=20.0) -> bool:
    end = time.time() + timeout
    while time.time() < end:
        if not port_in_use():
            return True
        time.sleep(0.25)
    return False


def start_server(cfg: dict, logfile: Path) -> subprocess.Popen:
    env = os.environ.copy()
    env.update({k: str(v) for k, v in (cfg.get("env") or {}).items()})
    # make sure the repo venv's executables are found
    venv_bin = ROOT / ".venv" / "bin"
    if venv_bin.is_dir():
        env["PATH"] = f"{venv_bin}:{env.get('PATH', '')}"
    cmd = ["taskset", "-c", SERVER_CPUS] + list(cfg["cmd"])
    fh = open(logfile, "wb")
    fh.write(f"$ {' '.join(cmd)}\n".encode())
    fh.flush()
    return subprocess.Popen(cmd, cwd=ROOT, env=env, stdout=fh, stderr=subprocess.STDOUT,
                            start_new_session=True)


def wait_ready(proc: subprocess.Popen, timeout=20.0) -> tuple[bool, str]:
    end = time.time() + timeout
    url = f"http://{HOST}:{PORT}/ok"
    while time.time() < end:
        if proc.poll() is not None:
            return False, f"server exited early with code {proc.returncode}"
        try:
            with urllib.request.urlopen(url, timeout=1) as r:
                if r.status == 200:
                    return True, ""
        except Exception:
            pass
        time.sleep(0.2)
    return False, f"not ready within {timeout}s"


def stop_server(proc: subprocess.Popen) -> None:
    try:
        pgid = os.getpgid(proc.pid)
    except ProcessLookupError:
        pgid = None
    if pgid:
        try:
            os.killpg(pgid, signal.SIGTERM)
        except ProcessLookupError:
            pass
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        pass
    if pgid:
        # SIGKILL whatever is left in the group (workers may outlive the master)
        try:
            os.killpg(pgid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        pass
    if not wait_port_free(20):
        log("WARNING: port 8000 still in use after server stop; killing listeners")
        for c in psutil.net_connections(kind="tcp"):
            if c.laddr and c.laddr.port == PORT and c.status == "LISTEN" and c.pid:
                try:
                    psutil.Process(c.pid).kill()
                except psutil.Error:
                    pass
        wait_port_free(10)


def established_conns() -> int:
    try:
        return sum(1 for c in psutil.net_connections(kind="tcp")
                   if c.status == "ESTABLISHED" and
                   ((c.laddr and c.laddr.port == PORT) or (c.raddr and c.raddr.port == PORT)))
    except psutil.Error:
        return 0


def cooldown(seconds: float) -> None:
    time.sleep(seconds)
    end = time.time() + 30
    while time.time() < end and established_conns() > 0:
        time.sleep(1)


# ---------------------------------------------------------------- resource sampling
class Sampler(threading.Thread):
    def __init__(self, root_pid: int):
        super().__init__(daemon=True)
        self.root_pid = root_pid
        self.stop_ev = threading.Event()
        self.cpu: list[float] = []
        self.rss: list[float] = []
        self.nprocs: list[int] = []
        self.procs: dict[int, psutil.Process] = {}

    def _tree(self):
        try:
            root = psutil.Process(self.root_pid)
            return [root] + root.children(recursive=True)
        except psutil.Error:
            return []

    def run(self):
        self._sample(prime=True)
        while not self.stop_ev.wait(SAMPLE_INTERVAL):
            self._sample()

    def _sample(self, prime=False):
        cpu = rss = 0.0
        tree = self._tree()
        for p in tree:
            if p.pid not in self.procs:
                self.procs[p.pid] = p
                try:
                    p.cpu_percent(None)  # prime
                except psutil.Error:
                    pass
                continue  # new process: no valid interval yet
            q = self.procs[p.pid]
            try:
                cpu += q.cpu_percent(None)
                rss += q.memory_info().rss
            except psutil.Error:
                pass
        # RSS of newly seen procs too
        for p in tree:
            if self.procs.get(p.pid) is p:
                try:
                    rss += p.memory_info().rss
                except psutil.Error:
                    pass
        alive = {p.pid for p in tree}
        for pid in list(self.procs):
            if pid not in alive:
                del self.procs[pid]
        if not prime:
            self.cpu.append(cpu)
            self.rss.append(rss / 1048576)
            self.nprocs.append(len(tree))

    def stop(self) -> dict:
        self.stop_ev.set()
        self.join(timeout=5)
        n = len(self.cpu)
        return {
            "samples": n,
            "avg_cpu_percent": sum(self.cpu) / n if n else None,
            "max_cpu_percent": max(self.cpu) if n else None,
            "avg_rss_mb": sum(self.rss) / n if n else None,
            "max_rss_mb": max(self.rss) if n else None,
            "max_procs": max(self.nprocs) if n else None,
            "note": "cpu% summed over server process tree; 100% == one core (server pinned to 2 cores)",
        }


# ---------------------------------------------------------------- k6
def run_k6(script: str, env_extra: dict, summary_path: Path | None, server_pid: int,
           duration_s: float, log_path: Path | None = None) -> tuple[int, dict, str]:
    env = os.environ.copy()
    env.update({k: str(v) for k, v in env_extra.items()})
    if summary_path:
        env["SUMMARY_PATH"] = str(summary_path)
    cmd = ["taskset", "-c", K6_CPUS, str(K6), "run", "--quiet", "--no-color", str(ROOT / "k6" / script)]
    sampler = Sampler(server_pid)
    sampler.start()
    kp = subprocess.Popen(cmd, cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    ksampler = Sampler(kp.pid)  # k6 CPU (to detect load-generator saturation; k6 pinned to 2 cores)
    ksampler.start()
    try:
        out, _ = kp.communicate(timeout=duration_s + 120)
        rc = kp.returncode
    except subprocess.TimeoutExpired:
        kp.kill()
        out, _ = kp.communicate()
        rc, out = -1, f"k6 timeout\n{out}"
    res = sampler.stop()
    kres = ksampler.stop()
    res["k6_avg_cpu_percent"] = kres["avg_cpu_percent"]
    res["k6_max_cpu_percent"] = kres["max_cpu_percent"]
    return rc, res, out


def write_json(path: Path, obj) -> None:
    path.write_text(json.dumps(obj, indent=2, default=str))


def bench_config(cfg: dict, args, outroot: Path, sysinfo: dict, vers: dict) -> None:
    name = cfg["name"]
    out = outroot / name
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("*"):
        if old.is_file():
            old.unlink()
    meta = {"config": cfg, "versions": vers, "limits": sysinfo, "started": now(), "status": "running",
            "params": {"duration": args.duration, "rate": args.rate, "rate_each": args.rate_each,
                       "scenarios": args.scenarios, "cooldown": args.cooldown},
            "runs": {}}
    write_json(out / "meta.json", meta)
    log(f"=== {name}: starting server: {' '.join(cfg['cmd'])}")
    if port_in_use():
        log("WARNING: port 8000 already in use before start; waiting")
        if not wait_port_free(20):
            meta.update(status="failed", error="port 8000 busy before start", finished=now())
            write_json(out / "meta.json", meta)
            return
    proc = None
    dur_s = duration_seconds(args.duration)
    try:
        logmode = {"n": 0}

        def boot() -> subprocess.Popen:
            """(Re)start the server with a clean state (no leftover backlog of dead connections) + warmup."""
            logmode["n"] += 1
            pr = start_server(cfg, out / ("server.log" if logmode["n"] == 1 else f"server.{logmode['n']}.log"))
            ok, err = wait_ready(pr, 20)
            if not ok:
                stop_server(pr)
                raise RuntimeError(err)
            run_k6("sequential.js", {"ENDPOINT": "/ok", "RATE": 1000, "DURATION": "5s"}, None, pr.pid, 5)
            cooldown(2)
            return pr

        proc = boot()
        log("server ready; warmed up")
        first_phase = True
        if "sequential" in args.scenarios:
            for slug, path in ENDPOINTS.items():
                phase = f"sequential_{slug}"
                if not first_phase:  # overloaded servers keep a backlog of dead conns -> restart per phase
                    stop_server(proc)
                    proc = boot()
                first_phase = False
                log(f"{name}: {phase} @ {args.rate} rps for {args.duration}")
                sp = out / f"{phase}.json"
                rc, res, k6out = run_k6("sequential.js",
                                        {"ENDPOINT": path, "RATE": args.rate, "DURATION": args.duration},
                                        sp, proc.pid, dur_s)
                write_json(out / f"{phase}_resources.json", res)
                (out / f"{phase}.k6.log").write_text(k6out)
                meta["runs"][phase] = {"k6_exit": rc, "summary_exists": sp.exists(), "target_rps": args.rate,
                                       "duration": args.duration}
                if proc.poll() is not None:
                    raise RuntimeError(f"server died during {phase} (code {proc.returncode})")
                if rc != 0:
                    log(f"  k6 exit {rc}: {k6out[-300:]}")
                cooldown(args.cooldown)
        if "mixed" in args.scenarios:
            if not first_phase:
                stop_server(proc)
                proc = boot()
            log(f"{name}: mixed @ {args.rate_each} rps each for {args.duration}")
            sp = out / "mixed.json"
            rc, res, k6out = run_k6("mixed.js", {"RATE_EACH": args.rate_each, "DURATION": args.duration},
                                    sp, proc.pid, dur_s)
            write_json(out / "mixed_resources.json", res)
            (out / "mixed.k6.log").write_text(k6out)
            meta["runs"]["mixed"] = {"k6_exit": rc, "summary_exists": sp.exists(),
                                     "target_rps": args.rate_each, "duration": args.duration}
            if rc != 0:
                log(f"  k6 exit {rc}: {k6out[-300:]}")
        meta["status"] = "ok"
    except Exception as e:  # noqa: BLE001 - record and continue with next config
        log(f"FAILED {name}: {e}")
        meta["status"] = "failed"
        meta["error"] = str(e)
    finally:
        if proc is not None:
            stop_server(proc)
        meta["finished"] = now()
        write_json(out / "meta.json", meta)


def load_configs(path: str | None):
    if path:
        spec = importlib.util.spec_from_file_location("bench_configs_ext", path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
    else:
        sys.path.insert(0, str(ROOT))
        from bench import configs as mod  # type: ignore
    return list(mod.CONFIGS)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--only", default="", help="comma-separated config names")
    ap.add_argument("--scenarios", default="sequential,mixed")
    ap.add_argument("--duration", default="30s")
    ap.add_argument("--rate", type=int, default=10000, help="sequential target rps per endpoint")
    ap.add_argument("--rate-each", type=int, default=3000, help="mixed target rps per endpoint")
    ap.add_argument("--cooldown", type=float, default=10)
    ap.add_argument("--out", default="results/raw")
    ap.add_argument("--configs-file", default=None, help="alternative configs .py (testing)")
    args = ap.parse_args()
    args.scenarios = [s for s in args.scenarios.split(",") if s]

    if not K6.exists():
        print("tools/k6 missing: run scripts/install_k6.sh", file=sys.stderr)
        return 2
    cfgs = load_configs(args.configs_file)
    if args.only:
        wanted = [n for n in args.only.split(",") if n]
        known = {c["name"] for c in cfgs}
        missing = [n for n in wanted if n not in known]
        if missing:
            print(f"unknown config(s): {missing}; known: {sorted(known)}", file=sys.stderr)
            return 2
        cfgs = [c for c in cfgs if c["name"] in wanted]
    outroot = (ROOT / args.out) if not os.path.isabs(args.out) else Path(args.out)
    outroot.mkdir(parents=True, exist_ok=True)
    sysinfo = check_limits()
    vers = versions()
    log(f"{len(cfgs)} config(s); scenarios={args.scenarios}")
    try:
        for cfg in cfgs:
            bench_config(cfg, args, outroot, sysinfo, vers)
    except KeyboardInterrupt:
        log("interrupted")
        return 130
    log("done")
    return 0


if __name__ == "__main__":
    sys.exit(main())
