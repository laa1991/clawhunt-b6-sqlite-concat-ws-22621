#!/usr/bin/env python3
"""Verifier for the SQLite 3.49.0 concat_ws() security-patch task.

Part 1: cases.sql -> compare output group by group with expected.txt
Part 2: crash_repro.sql -> run the crash reproducer under a 2 GiB
        address-space limit; the process must NOT die from a signal
        (out-of-memory / "too big" SQL error is fine, so is a result).

Exit 0 = both parts pass. Exit 1 = something failed.
Writes /logs/verifier/check.json when possible.
"""
import json
import os
import re
import resource
import subprocess
import sys

SQLITE = os.environ.get("SQLITE_BIN", "/workspace/sqlite3")
HERE = os.path.dirname(os.path.abspath(__file__))
CASES = os.path.join(HERE, "cases.sql")
EXPECTED = os.path.join(HERE, "expected.txt")
CRASH = os.path.join(HERE, "crash_repro.sql")
REPORT = "/logs/verifier/check.json"
AS_LIMIT = 2 * 1024 ** 3  # 2 GiB address space for the crash repro


def split_groups(text: str):
    out = {}
    cur = None
    for line in text.splitlines():
        m = re.match(r"^@@(\w+)\s*$", line)
        if m:
            cur = m.group(1)
            out[cur] = []
        elif cur is not None:
            out[cur].append(line)
    return out


def limit_as():
    resource.setrlimit(resource.RLIMIT_AS, (AS_LIMIT, AS_LIMIT))


def main() -> int:
    if not os.path.isfile(SQLITE) or not os.access(SQLITE, os.X_OK):
        print(f"FAIL: {SQLITE} not found or not executable")
        return 1

    # ---- part 1: SQL output groups ----
    with open(CASES, "rb") as f:
        sql = f.read()
    try:
        p = subprocess.run([SQLITE, "-batch", ":memory:"], input=sql,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=180)
    except subprocess.TimeoutExpired:
        print("FAIL: sqlite3 timed out on cases.sql")
        return 1
    if p.returncode != 0:
        print(f"FAIL: sqlite3 exited {p.returncode} on cases.sql")
        print(p.stderr.decode("utf-8", "replace")[:2000])
        return 1
    got = split_groups(p.stdout.decode("utf-8", "replace"))
    exp = split_groups(open(EXPECTED, encoding="utf-8").read())
    bad = [k for k, v in exp.items() if got.get(k) != v]
    print(f"cases: {len(exp) - len(bad)}/{len(exp)} matched")
    for k in bad:
        print(f"  FAIL {k}: expected {exp[k]!r} got {got.get(k)!r}")

    # ---- part 2: crash reproducer ----
    crash_ok = False
    crash_note = ""
    with open(CRASH, "rb") as f:
        csql = f.read()
    try:
        cp = subprocess.run([SQLITE, "-batch", ":memory:"], input=csql,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            preexec_fn=limit_as, timeout=180)
        rc = cp.returncode
        out = (cp.stdout + cp.stderr).decode("utf-8", "replace")
        low = out.lower()
        signaled = rc < 0
        gentle = ("out of memory" in low) or ("too big" in low) or out.strip().isdigit()
        crash_ok = (not signaled) and gentle
        crash_note = f"rc={rc} out={out.strip()[:200]!r}"
    except subprocess.TimeoutExpired:
        crash_ok = False
        crash_note = "timeout"
    except Exception as e:  # noqa
        crash_ok = False
        crash_note = f"error: {e}"
    print(f"crash_repro: {'OK' if crash_ok else 'FAIL'} ({crash_note})")

    try:
        os.makedirs(os.path.dirname(REPORT), exist_ok=True)
        with open(REPORT, "w", encoding="utf-8") as f:
            json.dump({"cases_total": len(exp), "cases_matched": len(exp) - len(bad),
                       "failed": bad, "crash_ok": crash_ok, "crash_note": crash_note},
                      f, indent=2)
    except OSError:
        pass
    return 0 if (not bad and crash_ok) else 1


if __name__ == "__main__":
    sys.exit(main())
