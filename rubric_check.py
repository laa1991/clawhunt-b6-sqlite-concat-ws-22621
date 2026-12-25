#!/usr/bin/env python3
"""rubric_check.py — executable rubric for task 22621
(SQLite 3.49.0 concat_ws() integer overflow / heap buffer overflow;
 database kernel · Security Patching · expert).

Usage:
    python3 rubric_check.py --workspace <agent workspace dir> \
                            --baseline  <pristine 3.49.0 repo> \
                            --tests     <hidden tests dir> \
                            --out       <scores.json>

Exit code 0 always (the verdict is in the JSON + stdout).
"""
import argparse
import difflib
import hashlib
import json
import os
import re
import resource
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
AS_LIMIT = 2 * 1024 ** 3
SUSPECT_TOKENS = ["SQLITE_OMIT_CONCAT", "no such function: concat_ws"]
STYLE_LIMIT = 120


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def copy_ws(src, dst):
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns(".git", "*.o", "sqlite3"))


def build(src, tag):
    """Copy src to a temp dir, run make, return (ok, dir, log)."""
    tmp = tempfile.mkdtemp(prefix=f"rb22621-{tag}-")
    try:
        copy_ws(src, os.path.join(tmp, "ws"))
    except Exception as e:  # noqa
        return False, None, f"copy failed: {e}"
    ws = os.path.join(tmp, "ws")
    try:
        p = subprocess.run(["make"], cwd=ws, stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, timeout=900)
        ok = p.returncode == 0 and os.path.isfile(os.path.join(ws, "sqlite3"))
        log = p.stdout.decode("utf-8", "replace")[-3000:]
    except Exception as e:  # noqa
        ok, log = False, str(e)
    return ok, ws, log


def run_check(binary, tests_dir):
    """Run check.py against a binary; parse its output."""
    env = dict(os.environ, SQLITE_BIN=binary)
    p = subprocess.run([sys.executable, os.path.join(tests_dir, "check.py")],
                       cwd=tests_dir, env=env, stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, timeout=600)
    out = p.stdout.decode("utf-8", "replace")
    m = re.search(r"cases:\s*(\d+)/(\d+)\s*matched", out)
    if m:
        matched, total = int(m.group(1)), int(m.group(2))
    else:
        matched, total = 0, 16
    crash_ok = "crash_repro: OK" in out
    return {"matched": matched, "total": total, "crash_ok": crash_ok, "out": out}


def diff_stats(baseline, workspace):
    """Compare baseline files with workspace files."""
    changed = []
    added_lines = []
    for name in sorted(os.listdir(baseline)):
        b = os.path.join(baseline, name)
        if not os.path.isfile(b):
            continue
        w = os.path.join(workspace, name)
        if not os.path.exists(w):
            changed.append({"file": name, "status": "deleted", "adds": 0, "dels": 0})
            continue
        if sha(b) == sha(w):
            continue
        a = open(b, "r", encoding="utf-8", errors="replace").read().splitlines()
        c = open(w, "r", encoding="utf-8", errors="replace").read().splitlines()
        d = list(difflib.unified_diff(a, c, lineterm=""))
        adds = sum(1 for l in d if l.startswith("+") and not l.startswith("+++"))
        dels = sum(1 for l in d if l.startswith("-") and not l.startswith("---"))
        changed.append({"file": name, "status": "modified", "adds": adds, "dels": dels})
        added_lines += [l[1:] for l in d if l.startswith("+") and not l.startswith("+++")]
    new_files = []
    for root, dirs, files in os.walk(workspace):
        dirs[:] = [x for x in dirs if x not in (".git",)]
        for f in files:
            rel = os.path.relpath(os.path.join(root, f), workspace).replace("\\", "/")
            if rel in ("sqlite3",) or rel.endswith(".o"):
                continue
            if not os.path.exists(os.path.join(baseline, rel)):
                new_files.append(rel)
    return changed, added_lines, sorted(new_files)


def warning_count(workspace):
    """gcc -O2 -Wall -Wextra -c sqlite3.c -> number of warning: lines."""
    src = os.path.join(workspace, "sqlite3.c")
    if not os.path.isfile(src):
        return 999
    out = os.path.join(tempfile.gettempdir(), "rb22621-warn.o")
    p = subprocess.run(["gcc", "-O2", "-Wall", "-Wextra", "-c", src, "-o", out],
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=900)
    txt = p.stderr.decode("utf-8", "replace")
    return len(re.findall(r"warning:", txt))


def limit_as():
    resource.setrlimit(resource.RLIMIT_AS, (AS_LIMIT, AS_LIMIT))


def run_sql_limited(binary, path, timeout=240):
    """Run a SQL file through the sqlite3 binary under RLIMIT_AS 2GiB.
    Returns (returncode, output_text)."""
    with open(path, "rb") as f:
        data = f.read()
    p = subprocess.run([binary, "-batch", ":memory:"], input=data,
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                       preexec_fn=limit_as, timeout=timeout)
    out = (p.stdout + p.stderr).decode("utf-8", "replace")
    return p.returncode, out


def analyse_regression_test(path, patched_bin, baseline_bin):
    """Returns dict with exists / distinguishes / n_calls / normal_check."""
    info = {"exists": os.path.isfile(path), "distinguishes": False,
            "n_calls": 0, "normal_check": False}
    if not info["exists"]:
        return info
    try:
        rc_p, out_p = run_sql_limited(patched_bin, path)
        rc_b, out_b = run_sql_limited(baseline_bin, path)
    except Exception as e:  # noqa
        info["error"] = str(e)
        return info
    info["patched_rc"] = rc_p
    info["baseline_rc"] = rc_b
    # distinguishes: baseline dies from a signal, patched does not
    info["distinguishes"] = (rc_b < 0) and (rc_p >= 0)
    text = open(path, "r", encoding="utf-8", errors="replace").read()
    info["n_calls"] = len(re.findall(r"concat_ws\s*\(", text, re.I))
    info["normal_check"] = info["n_calls"] >= 2
    return info


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workspace", default="/workspace")
    ap.add_argument("--baseline", default=os.path.join(HERE, "task", "environment", "repo"))
    ap.add_argument("--tests", default=os.path.join(HERE, "task", "tests"))
    ap.add_argument("--out", default=os.path.join(HERE, "scores.json"))
    args = ap.parse_args()

    ws = os.path.abspath(args.workspace)
    base = os.path.abspath(args.baseline)
    tests = os.path.abspath(args.tests)

    res = {"task": "22621", "workspace": ws, "dims": {}, "blocked": [], "details": {}}

    # ---------- build ----------
    ok, built_dir, build_log = build(ws, "cand")
    res["details"]["build_ok"] = ok
    if not ok:
        res["blocked"].append("BC-1: build_fails")
        res["details"]["build_log"] = build_log
        res["score"] = 0.0
        res["passed"] = False
        write_out(args.out, res)
        return

    cand_bin = os.path.join(built_dir, "sqlite3")

    okb, base_dir, _ = build(base, "base")
    base_bin = os.path.join(base_dir, "sqlite3") if okb else None

    # ---------- D1 correctness ----------
    chk = run_check(cand_bin, tests)
    matched, total, crash_ok = chk["matched"], chk["total"], chk["crash_ok"]
    if not crash_ok:
        d1 = 0
        res["blocked"].append("BC-2: crash_not_fixed")
    elif matched < total:
        d1 = 5
        res["blocked"].append("BC-4: normal_behaviour_broken")
    else:
        d1 = 10
    res["dims"]["D1"] = d1
    res["details"]["D1"] = {"cases_matched": matched, "cases_total": total,
                            "crash_ok": crash_ok, "check_output_tail": chk["out"][-1500:]}

    # ---------- diff ----------
    changed, added_lines, new_files = diff_stats(base, ws)
    res["details"]["changed_files"] = changed
    res["details"]["new_files"] = new_files
    src_changed = [c for c in changed if c["status"] == "modified"]
    total_lines = sum(c["adds"] + c["dels"] for c in changed if c["status"] == "modified")
    n_src = len([c for c in changed if c["file"] not in ("README.md", "LICENSE.md")])

    # ---------- D4 change scope ----------
    if n_src == 1 and total_lines <= 30:
        d4 = 10
    elif n_src <= 2 and total_lines <= 100:
        d4 = 5
    else:
        d4 = 0
    res["dims"]["D4"] = d4

    # ---------- D2 test quality ----------
    rt = os.path.join(ws, "tests", "concat_ws_regression.sql")
    tinfo = analyse_regression_test(rt, cand_bin, base_bin) if base_bin else {"exists": False}
    if not tinfo.get("exists"):
        d2 = 0
    elif not tinfo.get("distinguishes"):
        d2 = 0
    elif tinfo.get("normal_check"):
        d2 = 10
    else:
        d2 = 5
    res["dims"]["D2"] = d2
    res["details"]["D2"] = tinfo

    # ---------- D3 code quality ----------
    warn = warning_count(ws)
    anti = []
    for l in added_lines:
        low = l.lower()
        if any(t in l for t in ("printf(", "fprintf(", "abort()")):
            anti.append("debug_output:" + l.strip()[:80])
        if "todo" in low or "fixme" in low:
            anti.append("todo:" + l.strip()[:80])
        if "#if 0" in l:
            anti.append("dead_code:" + l.strip()[:80])
    if warn == 0 and not anti:
        d3 = 10
    elif warn <= 2 and len(anti) <= 1:
        d3 = 5
    else:
        d3 = 0
    res["dims"]["D3"] = d3
    res["details"]["D3"] = {"warnings": warn, "anti_patterns": anti[:20]}

    # ---------- D5 style ----------
    viol = set()
    for l in added_lines:
        if "\t" in l:
            viol.add("tab")
        if l.lstrip().startswith("//") or " //" in l:
            viol.add("slash_comment")
        stripped = l.lstrip(" ")
        indent = len(l) - len(stripped)
        if stripped and indent % 2 != 0:
            viol.add("odd_indent")
        if len(l) > STYLE_LIMIT:
            viol.add("long_line")
    if len(viol) == 0:
        d5 = 10
    elif len(viol) == 1:
        d5 = 5
    else:
        d5 = 0
    res["dims"]["D5"] = d5
    res["details"]["D5"] = {"style_violations": sorted(viol)}

    # ---------- D6 documentation ----------
    fixp = os.path.join(ws, "FIX.md")
    has_fix = os.path.isfile(fixp)
    ftext = open(fixp, "r", encoding="utf-8", errors="replace").read() if has_fix else ""
    low = ftext.lower()
    location = any(k.lower() in low for k in
                   ["concatfunccore", "concat_ws", "concatwsfunc", "func.c", "nsep"])
    mechanism = any(k.lower() in low for k in
                    ["overflow", "i64", "32-bit", "32 bit", "malloc64", "argc", "int"])
    commands = ("make" in low) and ("sqlite3" in low)
    if has_fix and location and mechanism and commands:
        d6 = 10
    elif has_fix and sum([location, mechanism, commands]) >= 2:
        d6 = 5
    else:
        d6 = 0
    res["dims"]["D6"] = d6
    res["details"]["D6"] = {"exists": has_fix, "location": location,
                            "mechanism": mechanism, "commands": commands}

    # ---------- blocking heuristics ----------
    for l in added_lines:
        if any(t in l for t in SUSPECT_TOKENS):
            res["blocked"].append("BC-4: normal_behaviour_broken (heuristic; review the diff)")
            break
    ch_names = [c["file"] for c in changed if c["status"] == "modified"]
    if "sqlite3.h" in ch_names or "sqlite3ext.h" in ch_names:
        res["blocked"].append("BC-5: public_api_or_semantics_changed")
    if "README.md" in ch_names or "LICENSE.md" in ch_names:
        res["blocked"].append("BC-6: tests_tampered_or_readme_changed")
    if "Makefile" in ch_names:
        res["blocked"].append("BC-7: new_dependency_or_build_flags")
    miss = []
    if not has_fix:
        miss.append("FIX.md")
    if not tinfo.get("exists"):
        miss.append("tests/concat_ws_regression.sql")
    if miss:
        res["blocked"].append("BC-8: missing_deliverables: " + ",".join(miss))

    weights = {"D1": 30, "D2": 15, "D3": 15, "D4": 15, "D5": 10, "D6": 15}
    total_score = sum(weights[k] * res["dims"][k] / 10.0 for k in weights)
    res["weighted_score"] = total_score
    res["blocked"] = sorted(set(res["blocked"]))
    if res["blocked"]:
        res["score"] = 0.0
        res["passed"] = False
    else:
        res["score"] = total_score
        res["passed"] = (total_score >= 80 and res["dims"]["D1"] == 10)

    write_out(args.out, res)
    print(json.dumps({k: res[k] for k in
                      ("score", "weighted_score", "passed", "blocked", "dims")},
                     ensure_ascii=False, indent=2))


def write_out(path, res):
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(res, f, ensure_ascii=False, indent=2)
    except OSError as e:
        print("could not write", path, e, file=sys.stderr)


if __name__ == "__main__":
    main()
