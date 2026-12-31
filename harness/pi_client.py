#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
slm-auditor-bench - inference client on the Pi 5 (harness spec §1, §5, §6; protocol §6, §8)

Python 3 standard library only, so the Pi needs no new package (spec §1, confirmed 2026-12-02
on Python 3.13.5). It sends the requests of a job (built on the laptop by prepare_job.py) to the
llama-server already running on 127.0.0.1 with one model (protocol §8), and saves the answers.

  pi_client.py --job ~/jobs/<ID> --model gemma-4-E4B-it --mode constrained|free|both
               [--out ~/runs] [--server http://127.0.0.1:8080] [--server-log PATH]

  --mode constrained  the schema constraint (D-H1): response_format with the job's grammar schema
  --mode free         no constraint (D-H1 sensitivity run, Gemma 4 E4B only)
  --mode both         each request twice, with and without the constraint, alternating which goes
                      first from one request to the next (spec §5, the slowdown measurement)

Before the first request: the session conditions of protocol §6 (swap off, governor
"performance", apt timers inactive), the server's /props (one slot, n_ctx 8192, the model file
named by --model) and the sha256 of the GGUF file against the job's table. Any mismatch stops
the run before anything is sent.

Before every request: the session conditions again (a run stops, resumable, if one breaks),
racire (waits while the integer part of the temperature is >= 50 °C, polling every 15 s, and
records the value that let it start) and stare; after it, stare again. A 5-second sampler writes
sampler.csv for the whole run (protocol §6).

Per request (protocol §6 [A, 2026-12-03]): the pages written to swap during the request (pswpout
from /proc/vmstat before and after), whether swap was on when it ended (it is off when a request
starts, or the run stops), and whether throttling occurred during it: a "now" bit (0-3) of
get_throttled at the end of the request or in a sampler reading taken during it, or a "since
boot" bit (16-19) that was not set before the request and is set after it. A request with swap or
throttling stays valid and is not repeated; its duration is flagged (duration_flags).

Output, in --out/<job>/<model>/<mode>/:
  run.json        the run: client version, job.json sha256, conditions, /props, GGUF sha256
  requests.jsonl  one line per request, with no response content: key, mode, order, racire,
                  stare before and after, HTTP status, finish_reason, tokens, timings, wall time,
                  sha256 of the request body and of the response, swap_out_pages,
                  throttled_during with the bits seen (throttle_bits_during), duration_flags
                  (swap_out, swap_on, throttled, state_unreadable) and throttled_after (the raw
                  state after the request, "since boot" bits included, kept from 0.2.0)
  raw/<key>.json  the server's response as received (the only file with response content)
  sampler.csv     time, temperature, throttled, MemAvailable (kB), every 5 s

The console shows progress, times and state only, never response content (spec §6, blinding).
A request already in requests.jsonl with HTTP 200 is skipped, so a stopped run resumes.
The client refuses a job with test requests unless the job carries the second freeze (spec §9).

Reused answers (0.4.0): a request that prepare_job.py 0.2.0 marked same_as (its messages identical
to an earlier request of the job, e.g. one test shard shared by several configurations) is not
sent. With greedy decoding its answer is the answer of the first; once that one is answered, its
raw file is copied for the other request (sha256 checked) and a record marked same_as is written,
with the status, finish_reason, usage and hashes of the first and no measurements (no wall time,
timings or state): timing_report.py leaves these records out. Done at the start of a run (for a
resumed one) and at its end.

Exit codes: 0 ok, 1 a check stopped the run, 2 usage error.
"""
import argparse, datetime, hashlib, json, os, re, shutil, subprocess, sys, threading, time, urllib.error, urllib.request

VERSION = "0.4.0"
TEMP_LIMIT = 50          # protocol §6 [A]: start only below 50 °C (integer part, as in the shell racire)
RACIRE_POLL_S = 15
SAMPLER_S = 5
THROTTLE_NOW = 0x0000F          # get_throttled bits 0-3: under-voltage, arm frequency capped, throttled, soft temp limit
THROTTLE_SINCE_BOOT = 0xF0000   # bits 16-19: the same conditions, occurred since boot (they stay set)
HTTP_TIMEOUT_S = 3600    # one request can take tens of minutes on the Pi


def now():
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def sha256_file(path, chunk=1 << 22):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(chunk)
            if not b:
                return h.hexdigest()
            h.update(b)


def sh(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    return r.stdout.strip()


# ---------------------------------------------------------------- thermal state (protocol §6)

def temp_c():
    out = sh(["vcgencmd", "measure_temp"])          # temp=48.8'C
    m = re.search(r"([0-9]+(?:\.[0-9]+)?)", out)
    if not m:
        raise RuntimeError(f"vcgencmd measure_temp: unexpected output {out!r}")
    return float(m.group(1))


def racire():
    """Waits until the integer part of the temperature is below the limit; returns that reading."""
    waited = 0
    while True:
        t = temp_c()
        if int(t) < TEMP_LIMIT:
            return {"temp_c": t, "waited_s": waited, "time": now()}
        time.sleep(RACIRE_POLL_S)
        waited += RACIRE_POLL_S


def stare():
    mem = sh(["free", "-m"]).splitlines()
    return {"time": now(), "temp": sh(["vcgencmd", "measure_temp"]),
            "throttled": sh(["vcgencmd", "get_throttled"]),
            "clock_arm": sh(["vcgencmd", "measure_clock", "arm"]),
            "free_m": mem[1] if len(mem) > 1 else "",
            "swap": sh(["swapon", "--show", "--noheadings"]),
            "pswpout": vmstat("pswpout")}


def thr_bits(text):
    """'throttled=0x50000' -> 0x50000; None if unreadable."""
    try:
        return int(str(text).split("=")[-1].strip(), 16)
    except ValueError:
        return None


def vmstat(key):
    """A counter from /proc/vmstat (pswpout: pages swapped out since boot)."""
    try:
        for line in open("/proc/vmstat"):
            k, v = line.split()
            if k == key:
                return int(v)
    except OSError:
        pass
    return None


class Sampler(threading.Thread):
    def __init__(self, path):
        super().__init__(daemon=True)
        self.path, self.stop_ev = path, threading.Event()
        self.lock, self.seen = threading.Lock(), []   # (monotonic time, get_throttled bits) for the per-request check

    def now_bits_between(self, t0, t1):
        """OR of the "now" throttling bits read between t0 and t1 (monotonic); forgets readings up to t1."""
        with self.lock:
            bits = 0
            for t, b in self.seen:
                if t0 <= t <= t1 and b is not None:
                    bits |= b & THROTTLE_NOW
            self.seen = [(t, b) for t, b in self.seen if t > t1]
        return bits

    def run(self):
        with open(self.path, "a", encoding="utf-8") as f:
            while not self.stop_ev.is_set():
                try:
                    t = sh(["vcgencmd", "measure_temp"])
                    t = "".join(c for c in t if c.isdigit() or c == ".")
                    thr = sh(["vcgencmd", "get_throttled"]).split("=")[-1]
                    with self.lock:
                        self.seen.append((time.monotonic(), thr_bits(thr)))
                    avail = ""
                    for line in open("/proc/meminfo"):
                        if line.startswith("MemAvailable"):
                            avail = line.split()[1]
                    f.write(f"{now()},{t},{thr},{avail}\n")
                    f.flush()
                except Exception as e:  # the sampler never stops the run
                    f.write(f"{now()},error,{type(e).__name__},\n")
                self.stop_ev.wait(SAMPLER_S)


# ---------------------------------------------------------------- server

def http_json(url, body=None, timeout=60):
    data = None if body is None else body
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"},
                                 method="POST" if body is not None else "GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def conditions():
    """Session conditions of protocol §6; returns (dict, list of problems)."""
    gov_path = "/sys/devices/system/cpu/cpufreq/policy0/scaling_governor"
    c = {"swap": sh(["swapon", "--show", "--noheadings"]),
         "governor": open(gov_path).read().strip() if os.path.exists(gov_path) else "",
         "apt_daily_timer": sh(["systemctl", "is-active", "apt-daily.timer"]),
         "apt_daily_upgrade_timer": sh(["systemctl", "is-active", "apt-daily-upgrade.timer"]),
         "kernel": sh(["uname", "-r"]), "python": sys.version.split()[0]}
    problems = []
    if c["swap"]:
        problems.append("swap is on (sudo swapoff -a)")
    if c["governor"] != "performance":
        problems.append(f"governor is '{c['governor']}', not 'performance'")
    for k in ("apt_daily_timer", "apt_daily_upgrade_timer"):
        if c[k] == "active":
            problems.append(f"{k.replace('_', '-')} is active (protocol §6: stopped during measurements)")
    return c, problems


def check_server(server, model, job):
    """/props must show one slot, n_ctx 8192 and the model file named by --model; returns (props, problems)."""
    st, raw = http_json(server + "/props")
    if st != 200:
        return None, [f"/props answered HTTP {st}"]
    props = json.loads(raw)
    problems = []
    path = props.get("model_path", "")
    want = job["models"].get(model)
    if not want:
        problems.append(f"--model {model} is not in the job's model table {sorted(job['models'])}")
    elif os.path.basename(path) != want["gguf"]:
        problems.append(f"server has {os.path.basename(path) or '?'} loaded, --model {model} needs {want['gguf']}")
    n_ctx = (props.get("default_generation_settings") or {}).get("n_ctx")
    if n_ctx != 8192:
        problems.append(f"server n_ctx is {n_ctx}, protocol §8 says 8192")
    if props.get("total_slots") not in (None, 1):
        problems.append(f"server has {props.get('total_slots')} slots, protocol §8 says 1")
    return props, problems


# ---------------------------------------------------------------- run

def load_done(path):
    done = set()
    if os.path.exists(path):
        for line in open(path, encoding="utf-8"):
            rec = json.loads(line)
            if rec.get("http_status") == 200:
                done.add((rec["key"], rec["mode"]))
    return done


def raw_name_of(key, mode, mode_arg):
    return f"{key}.json" if mode_arg != "both" else f"{key}.{mode}.json"


def reuse(job, run_dir, log_path, mode_arg):
    """Writes the answers of the requests marked same_as whose first request is answered; returns how many."""
    recs = {}
    if os.path.exists(log_path):
        with open(log_path, encoding="utf-8") as f:
            for line in f:
                rec = json.loads(line)
                if rec.get("http_status") == 200:
                    recs[(rec["key"], rec["mode"])] = rec
    modes = ["constrained", "free"] if mode_arg == "both" else [mode_arg]
    n = 0
    for r in job["requests"]:
        src = r.get("same_as")
        if not src:
            continue
        for m in modes:
            if (r["key"], m) in recs or (src, m) not in recs:
                continue
            first = recs[(src, m)]
            raw_name = raw_name_of(r["key"], m, mode_arg)
            dst = os.path.join(run_dir, "raw", raw_name)
            shutil.copyfile(os.path.join(run_dir, first["raw_file"]), dst)
            if sha256_file(dst) != first["response_sha256"]:
                raise RuntimeError(f"copy of {first['raw_file']} does not match its response_sha256")
            rec = {"key": r["key"], "config": r["config"], "k": r["k"], "n": r["n"], "mode": m, "same_as": src,
                   "http_status": first["http_status"], "finish_reason": first.get("finish_reason"),
                   "usage": first.get("usage"), "request_sha256": first["request_sha256"],
                   "response_sha256": first["response_sha256"], "raw_file": f"raw/{raw_name}"}
            with open(log_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            recs[(r["key"], m)] = rec
            n += 1
    return n


def one_request(server, job_dir, req, job, mode):
    body = json.load(open(os.path.join(job_dir, req["request_file"]), encoding="utf-8"))
    body.update(job["generation"])
    if mode == "constrained":
        body["response_format"] = {"type": "json_schema",
                                   "json_schema": {"name": "audit_findings", "strict": True,
                                                   "schema": job["schema"]["grammar_schema"]}}
    data = json.dumps(body, ensure_ascii=False).encode("utf-8")
    t0 = time.monotonic()
    st, raw = http_json(server + "/v1/chat/completions", data, timeout=HTTP_TIMEOUT_S)
    wall = time.monotonic() - t0
    return data, st, raw, wall


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--job", required=True)
    ap.add_argument("--model", required=True, help="label as in the job's model table, e.g. gemma-4-E4B-it")
    ap.add_argument("--mode", required=True, choices=["constrained", "free", "both"])
    ap.add_argument("--out", default=os.path.expanduser("~/runs"))
    ap.add_argument("--server", default="http://127.0.0.1:8080")
    ap.add_argument("--server-log", help="llama-server --log-file, checked at the end for response text")
    ap.add_argument("--only", nargs="*", help="request keys to send (default: all)")
    a = ap.parse_args(argv)

    job_path = os.path.join(a.job, "job.json")
    job = json.load(open(job_path, encoding="utf-8"))
    if any(r["split"] != "dev" for r in job["requests"]) and not job.get("freeze"):
        print("refused: the job has test requests and no second freeze (spec §9)")
        return 1
    for r in job["requests"]:
        if sha256_file(os.path.join(a.job, r["request_file"])) != r["messages_sha256"]:
            print(f"refused: {r['request_file']} differs from job.json")
            return 1

    cond, problems = conditions()
    props, p2 = check_server(a.server, a.model, job)
    problems += p2
    if problems:
        print("refused:\n  - " + "\n  - ".join(problems))
        return 1
    print(f"{now()} hashing {props['model_path']} ...", flush=True)
    gguf_sha = sha256_file(props["model_path"])
    if gguf_sha != job["models"][a.model]["sha256"]:
        print(f"refused: GGUF sha256 {gguf_sha[:12]}… differs from the job's {job['models'][a.model]['sha256'][:12]}…")
        return 1

    run_dir = os.path.join(a.out, job["job_id"], a.model, a.mode)
    os.makedirs(os.path.join(run_dir, "raw"), exist_ok=True)
    log_path = os.path.join(run_dir, "requests.jsonl")
    done = load_done(log_path)
    run_meta = {"client": VERSION, "client_sha256": sha256_file(os.path.abspath(__file__)),
                "job_id": job["job_id"], "job_sha256": sha256_file(job_path), "model": a.model,
                "mode": a.mode, "started": now(), "conditions": cond, "gguf_sha256": gguf_sha,
                "server": a.server, "props": props, "resumed_with": len(done)}
    with open(os.path.join(run_dir, f"run-{datetime.datetime.now().strftime('%Y%m%d-%H%M%S')}.json"),
              "w", encoding="utf-8") as f:
        json.dump(run_meta, f, indent=2, ensure_ascii=False)

    reused = reuse(job, run_dir, log_path, a.mode)
    if reused:
        print(f"{now()} {reused} reused answer(s) written (same_as, from an earlier run)", flush=True)
    done = load_done(log_path)
    # same_as requests are never sent: their answer is the first one's (reuse)
    reqs = [r for r in job["requests"] if not r.get("same_as") and (not a.only or r["key"] in a.only)]
    plan = []
    for i, r in enumerate(reqs):
        if a.mode == "both":
            modes = ["constrained", "free"] if i % 2 == 0 else ["free", "constrained"]
        else:
            modes = [a.mode]
        plan += [(r, m, o) for o, m in enumerate(modes, 1)]
    todo = [p for p in plan if (p[0]["key"], p[1]) not in done]
    print(f"{now()} {a.model} {a.mode}: {len(todo)} of {len(plan)} request(s) to send", flush=True)

    sampler = Sampler(os.path.join(run_dir, "sampler.csv"))
    sampler.start()
    flagged = 0
    try:
        for idx, (r, mode, order) in enumerate(todo, 1):
            # The session conditions are checked before every request, not only at the start:
            # on 2026-12-02 swap came back on during a run (protocol §6 [A]: swap off while measuring).
            _, problems = conditions()
            if problems:
                print(f"{now()} stopped before [{idx}/{len(todo)}]:\n  - " + "\n  - ".join(problems) +
                      "\nfix the condition and run the same command again; done requests are skipped", flush=True)
                return 1
            rc = racire()
            before = stare()
            t0 = time.monotonic()
            data, st, raw, wall = one_request(a.server, a.job, r, job, mode)
            t1 = time.monotonic()
            after = stare()
            raw_name = raw_name_of(r["key"], mode, a.mode)
            with open(os.path.join(run_dir, "raw", raw_name), "wb") as f:
                f.write(raw)
            rec = {"key": r["key"], "config": r["config"], "k": r["k"], "n": r["n"], "mode": mode,
                   "order": order, "racire": rc, "stare_before": before, "stare_after": after,
                   "http_status": st, "wall_s": round(wall, 2), "request_sha256": sha256_bytes(data),
                   "response_sha256": sha256_bytes(raw), "raw_file": f"raw/{raw_name}"}
            fin, tok = "?", ""
            if st == 200:
                resp = json.loads(raw)
                ch = (resp.get("choices") or [{}])[0]
                fin = ch.get("finish_reason")
                rec.update({"finish_reason": fin, "usage": resp.get("usage"), "timings": resp.get("timings")})
                u = resp.get("usage") or {}
                tok = f"{u.get('prompt_tokens')}+{u.get('completion_tokens')} tok, "
            # Protocol §6 [A, 2026-12-03]: swap-out or throttling during the request leaves the answer
            # valid (not repeated); the duration is flagged and reported apart.
            swap_out = None
            if before["pswpout"] is not None and after["pswpout"] is not None:
                swap_out = rec["swap_out_pages"] = after["pswpout"] - before["pswpout"]
            thr = after["throttled"].split("=")[-1]
            rec["throttled_after"] = thr != "0x0"
            b0, b1 = thr_bits(before["throttled"]), thr_bits(after["throttled"])
            during = None
            if b0 is not None and b1 is not None:
                during = (b1 & THROTTLE_NOW) | sampler.now_bits_between(t0, t1) \
                    | (((b1 & ~b0) & THROTTLE_SINCE_BOOT) >> 16)
                rec["throttled_during"] = during != 0
                rec["throttle_bits_during"] = f"0x{during:x}"
            flags = (["state_unreadable"] if swap_out is None or during is None else []) \
                + (["swap_out"] if swap_out else []) + (["swap_on"] if after["swap"] else []) \
                + (["throttled"] if during else [])
            rec["duration_flags"] = flags
            flagged += bool(flags)
            with open(log_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            print(f"{now()} [{idx}/{len(todo)}] {r['config']} shard {r['k']}/{r['n']} {mode}: "
                  f"start {rc['temp_c']:.1f} °C (waited {rc['waited_s']} s), HTTP {st}, {tok}{fin}, "
                  f"{wall:.0f} s, throttled {thr}, swap-out {swap_out} pages"
                  + (f", duration flagged: {', '.join(flags)}" if flags else ""), flush=True)
    finally:
        sampler.stop_ev.set()
        sampler.join(timeout=10)

    reused = reuse(job, run_dir, log_path, a.mode)
    if reused:
        print(f"{now()} {reused} reused answer(s) written (same_as: identical to an earlier request, not sent)", flush=True)
    if flagged:
        print(f"{flagged} request(s) with swap or throttling during the request: answers valid, "
              f"durations flagged in requests.jsonl (duration_flags; protocol §6 [A, 2026-12-03])")
    if a.server_log:
        check_server_log(a.server_log, run_dir)
    print(f"{now()} done: {run_dir}")
    return 0


def check_server_log(log_path, run_dir):
    """Spec §6 [P]: does the server log hold response text? Prints only counts."""
    if not os.path.exists(log_path):
        print(f"server log check: {log_path} not found")
        return
    flat = " ".join(open(log_path, encoding="utf-8", errors="replace").read().split())
    hits = total = 0
    for name in sorted(os.listdir(os.path.join(run_dir, "raw"))):
        try:
            content = json.load(open(os.path.join(run_dir, "raw", name), encoding="utf-8"))["choices"][0]["message"]["content"]
        except Exception:
            continue
        probe = " ".join(content.split())[:60]
        if len(probe) < 20:
            continue
        total += 1
        hits += probe in flat
    print(f"server log check: response text found in the log for {hits} of {total} response(s)")


if __name__ == "__main__":
    sys.exit(main())
