#!/usr/bin/env python3
"""Da Homi harness: the craft leg (v2.3).

When the hunt comes back empty, or nothing it found fits, that is a build
order, not a blocker. This script runs the craft leg: write the spec and the
acceptance test first, build in a marked workspace, and prove it with real
attempts. A limitation claim is licensed only after BOTH a hunt receipt and
a failed craft receipt exist (see excuse_gate.py).

Subcommands:
    craft.py start "<capability>" --acceptance "<what proves it works>"
        Needs a fresh (24h) hunt receipt bound to the capability. Any hunt
        outcome qualifies, CONTINUE too: candidates can exist and still not
        fit. Creates da-homi-cache/crafts/<slug>-<UTC stamp>/SPEC.md and a
        craft receipt da-homi-cache/runs/craft-<UTC stamp>-<slug>.json.
    craft.py attempt <receipt.json> [--timeout 300] [--allow-install] -- <test command...>
        Vets the workspace first (vet.py). BLOCKED records a vet_blocked
        attempt and runs nothing. CLEAN and REVIEW proceed. Runs the test
        command in the workspace and records the attempt. Install-shaped
        commands are refused the same way trial.py refuses them.
    craft.py status [<receipt.json>]
        Outcome, attempt count, and workspace for one receipt, or for every
        craft receipt under 24 hours old.

Outcomes: CONTINUE (keep building), crafted (the test passed),
craft_failed (min_attempts honest failures, a blocker may now be reported).

Exit:
    start   0 = started, 2 = no hunt receipt (run the hunt first) or usage
    attempt 0 = crafted, 1 = failed (attempts left), install refused, or vet
            blocked, 3 = craft_failed, 2 = already crafted or usage
    status  0
"""
import argparse, glob, json, os, subprocess, sys, time
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import excuse_gate  # noqa: E402
import vet  # noqa: E402
from trial import INSTALL_SHAPES  # noqa: E402

CACHE = os.path.join(HERE, "..", "da-homi-cache")
MIN_ATTEMPTS = 3
DEFAULT_TIMEOUT = 300
FRESH = 24 * 3600
OUTPUT_TAIL = 2000


def _now(now):
    return now or datetime.now(timezone.utc)


def _dirs(cache_dir):
    root = os.path.abspath(cache_dir or CACHE)
    return os.path.join(root, "runs"), os.path.join(root, "crafts")


def slugify(text):
    # Same slug rule as da_homi.hunt.
    return "".join(c if c.isalnum() else "-" for c in text.lower())[:40].strip("-")


def _load(path):
    try:
        with open(path) as f:
            return json.load(f)
    except Exception:
        return None


def _fresh_files(runs_dir, now):
    files = sorted(glob.glob(os.path.join(runs_dir, "*.json")), key=os.path.getmtime, reverse=True)
    return [f for f in files if now.timestamp() - os.path.getmtime(f) < FRESH]


def find_hunt_receipt(capability, runs_dir, now=None):
    """Newest fresh hunt receipt (has an outcome, not a craft) bound to the capability."""
    now = _now(now)
    for f in _fresh_files(runs_dir, now):
        r = _load(f)
        if not isinstance(r, dict) or r.get("kind") == "craft" or r.get("outcome") is None:
            continue
        if excuse_gate.task_matches(r.get("task_query", ""), capability):
            return f, r
    return None, None


def _save(path, receipt):
    with open(path, "w") as f:
        json.dump(receipt, f, indent=2)


def start(capability, acceptance, cache_dir=None, now=None):
    now = _now(now)
    runs_dir, crafts_dir = _dirs(cache_dir)
    hunt_path, hunt = find_hunt_receipt(capability, runs_dir, now) if os.path.isdir(runs_dir) else (None, None)
    if not hunt_path:
        print(f'Run the hunt first: da_homi.py hunt "{capability}"')
        return 2
    hunt_path = os.path.abspath(hunt_path)
    stamp = now.strftime("%Y%m%dT%H%M%SZ")
    slug = slugify(capability)
    workspace = os.path.join(crafts_dir, f"{slug}-{stamp}")
    os.makedirs(workspace, exist_ok=True)
    created = now.isoformat()
    with open(os.path.join(workspace, "SPEC.md"), "w") as f:
        f.write(f"# Craft spec: {capability}\n\n"
                f"- Capability: {capability}\n"
                f"- Acceptance: {acceptance}\n"
                f"- Date: {created}\n"
                f"- Hunt receipt: {hunt_path} (outcome {hunt.get('outcome')})\n\n"
                f"## Plan\n\n")
    receipt = {
        "homi": "da-homi/craft-receipt",
        "version": 2,
        "kind": "craft",
        "task_query": capability,
        "acceptance": acceptance,
        "workspace": workspace,
        "hunt_receipt": hunt_path,
        "attempts": [],
        "min_attempts": MIN_ATTEMPTS,
        "outcome": "CONTINUE",
        "created": created,
    }
    os.makedirs(runs_dir, exist_ok=True)
    path = os.path.join(runs_dir, f"craft-{stamp}-{slug}.json")
    _save(path, receipt)
    print(f"WORKSPACE: {workspace}")
    print(f"RECEIPT: {path}")
    print("OUTCOME: CONTINUE. Write the plan in SPEC.md, build in the workspace, "
          "then prove it: craft.py attempt <receipt> -- <test command>")
    return 0


def _failures(receipt):
    return sum(1 for a in receipt["attempts"] if a.get("result") != "passed")


def attempt(receipt_path, command, timeout=DEFAULT_TIMEOUT, allow_install=False, now=None):
    receipt = _load(receipt_path)
    if not isinstance(receipt, dict) or receipt.get("kind") != "craft":
        print(f"craft.py: {receipt_path} is not a craft receipt.")
        return 2
    if receipt.get("outcome") == "crafted":
        print("craft.py: REFUSED. This craft already passed its test. Deliver it.")
        return 2
    if not command:
        print(__doc__)
        return 2
    workspace = receipt["workspace"]
    if not os.path.isdir(workspace):
        print(f"craft.py: workspace missing: {workspace}")
        return 2
    min_attempts = receipt.get("min_attempts", MIN_ATTEMPTS)
    hard, soft, _skipped = vet.scan(workspace)
    word, _code = vet.verdict(hard, soft)
    record = {"n": len(receipt["attempts"]) + 1, "command": command, "vet": word}
    if word == "BLOCKED":
        record.update({"result": "vet_blocked", "exit_code": None, "seconds": 0.0, "timed_out": False,
                       "allow_install": bool(allow_install),
                       "output": "\n".join(hard)[-OUTPUT_TAIL:], "when": _now(now).isoformat()})
        print("VET: BLOCKED. The command did not run. Fix the flagged code in the workspace.")
    else:
        joined = " ".join(command)
        if any(s in joined for s in INSTALL_SHAPES) and not allow_install:
            print("craft.py: REFUSED. Attempt command looks like an install. Read the install path first, "
                  "then pass --allow-install explicitly if it is safe.")
            return 1
        started = time.time()
        timed_out = False
        try:
            r = subprocess.run(command, cwd=workspace, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                               text=True, timeout=timeout)
            exit_code, output = r.returncode, r.stdout or ""
        except subprocess.TimeoutExpired as e:
            timed_out, exit_code = True, None
            out = e.stdout or ""
            output = out.decode(errors="ignore") if isinstance(out, bytes) else out
        except FileNotFoundError as e:
            exit_code, output = None, f"command not found: {e.filename}"
        result = "passed" if exit_code == 0 else ("timeout" if timed_out else "failed")
        record.update({"result": result, "exit_code": exit_code,
                       "seconds": round(time.time() - started, 2), "timed_out": timed_out,
                       "allow_install": bool(allow_install),
                       "output": output[-OUTPUT_TAIL:], "when": _now(now).isoformat()})
        print(f"VET: {word}")
        if output:
            print(output[-1000:])
    receipt["attempts"].append(record)
    if record["result"] == "passed":
        receipt["outcome"], code = "crafted", 0
    elif _failures(receipt) >= min_attempts:
        receipt["outcome"], code = "craft_failed", 3
    else:
        receipt["outcome"], code = "CONTINUE", 1
    _save(receipt_path, receipt)
    print(f"ATTEMPT {record['n']}: {record['result']}")
    print(f"OUTCOME: {receipt['outcome']}")
    if code == 0:
        print(f"CRAFTED at {workspace}. Deliver it. Log it in DA_HOMI_MEMORY.md under Installed if it will be reused.")
    elif code == 3:
        print(f"CRAFT_FAILED after {_failures(receipt)} failed attempts. A blocker may now be reported "
              "with the hunt receipt and this craft receipt.")
    else:
        left = min_attempts - _failures(receipt)
        print(f"{left} attempt(s) left before a blocker may be reported. Try a different approach.")
    return code


def _status_line(path, r):
    return (f"{r.get('outcome')}  attempts {len(r.get('attempts', []))} of {r.get('min_attempts', MIN_ATTEMPTS)}"
            f"  workspace {r.get('workspace')}  receipt {path}")


def status(receipt_path=None, cache_dir=None, now=None):
    if receipt_path:
        r = _load(receipt_path)
        if not isinstance(r, dict) or r.get("kind") != "craft":
            print(f"craft.py: {receipt_path} is not a craft receipt.")
            return 0
        print(_status_line(receipt_path, r))
        return 0
    runs_dir, _ = _dirs(cache_dir)
    found = 0
    if os.path.isdir(runs_dir):
        for f in _fresh_files(runs_dir, _now(now)):
            r = _load(f)
            if isinstance(r, dict) and r.get("kind") == "craft":
                print(_status_line(f, r))
                found += 1
    if not found:
        print("No craft receipts under 24 hours old.")
    return 0


def main(argv):
    # Options go before the "--", the test command goes after it (as in trial.py).
    if "--" in argv:
        opt_argv, cmd = argv[:argv.index("--")], argv[argv.index("--") + 1:]
    else:
        opt_argv, cmd = argv, []
    ap = argparse.ArgumentParser(prog="craft.py")
    sub = ap.add_subparsers(dest="cmd")
    s = sub.add_parser("start")
    s.add_argument("capability")
    s.add_argument("--acceptance", required=True)
    a = sub.add_parser("attempt")
    a.add_argument("receipt")
    a.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT)
    a.add_argument("--allow-install", action="store_true")
    st = sub.add_parser("status")
    st.add_argument("receipt", nargs="?")
    args = ap.parse_args(opt_argv)
    if args.cmd == "start":
        return start(args.capability, args.acceptance)
    if args.cmd == "attempt":
        return attempt(args.receipt, cmd, timeout=args.timeout, allow_install=args.allow_install)
    if args.cmd == "status":
        return status(args.receipt)
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
