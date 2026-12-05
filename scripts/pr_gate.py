#!/usr/bin/env python3
"""Observe checks before allowing a draft pull request for one committed change.

This is a procedural guard, not a sandbox or an authorization boundary. Run a
trusted copy with coordinator-owned task, review, receipt, and ledger files
outside the candidate checkout. Review identities are declarations, not verified
GitHub approvals. Anyone able to replace the gate/evidence or use GitHub tools
directly can bypass it. The caller must verify fresh remote refs before opening
and verify the returned PR afterwards. This program never publishes or merges.
"""
import argparse
import fnmatch
import hashlib
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import time
import uuid
from datetime import datetime, timezone


class Blocked(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise Blocked(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def load_json(path):
    raw = path.read_bytes()
    value = json.loads(raw)
    require(isinstance(value, dict), f"Expected a JSON object: {path.name}")
    return value, digest(raw)


def git(repo, *args):
    result = subprocess.run(["git", "-C", str(repo), *args], capture_output=True,
                            timeout=30, check=False)
    require(result.returncode == 0, f"Git operation failed: {args[0]}")
    return result.stdout


def canonical_origin(url):
    match = re.fullmatch(r"(?:https://github\.com/|git@github\.com:|ssh://git@github\.com/)([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+?)(?:\.git)?/?", url)
    require(match is not None, "Origin must identify a GitHub repository without embedded credentials")
    return match.group(1).lower()


def validate_task(task):
    require(task.get("version") == 1, "Unsupported task version")
    for key in ("task_id", "goal", "authority", "repository", "base_branch", "base_ref", "builder"):
        require(isinstance(task.get(key), str) and task[key].strip(), f"Missing task field: {key}")
    require(re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", task["repository"]), "Invalid repository name")
    require(task["base_ref"] in ("refs/heads/" + task["base_branch"], "refs/remotes/origin/" + task["base_branch"]),
            "Base ref must name the declared base branch")
    paths = task.get("allowed_paths")
    require(isinstance(paths, list) and paths, "Allowed paths must be explicitly scoped")
    for pattern in paths:
        require(isinstance(pattern, str) and pattern and not pattern.startswith(("/", "\\"))
                and ".." not in pattern.split("/") and "\\" not in pattern,
                "Invalid allowed path")
        prefix = re.split(r"[?*\[]", pattern, maxsplit=1)[0]
        require(prefix.strip("./"), "Unconstrained allowed paths are forbidden")
    checks = task.get("checks")
    require(isinstance(checks, list) and checks, "At least one real check is required")
    names = set()
    for check in checks:
        require(isinstance(check, dict), "Invalid check")
        name, argv, timeout = check.get("name"), check.get("argv"), check.get("timeout_seconds")
        require(isinstance(name, str) and name.strip() and name not in names, "Check names must be unique")
        names.add(name)
        require(isinstance(argv, list) and argv and all(isinstance(x, str) and x and "\0" not in x for x in argv),
                "Checks require a nonempty argv array")
        require(type(timeout) is int and 1 <= timeout <= 900, "Check timeout must be 1 to 900 seconds")


def snapshot(repo, task):
    root = Path(git(repo, "rev-parse", "--show-toplevel").decode().strip()).resolve()
    require(root == repo, "Use the repository root")
    require(not git(repo, "status", "--porcelain=v1", "--untracked-files=all"), "Working tree is dirty")
    origin = canonical_origin(git(repo, "remote", "get-url", "origin").decode().strip())
    require(origin == task["repository"].lower(), "Origin does not match the assigned repository")
    branch = git(repo, "symbolic-ref", "--quiet", "--short", "HEAD").decode().strip()
    require(branch != task["base_branch"], "Use a separate branch, not the base branch")
    head = git(repo, "rev-parse", "--verify", "HEAD^{commit}").decode().strip()
    base = git(repo, "rev-parse", "--verify", task["base_ref"] + "^{commit}").decode().strip()
    git(repo, "merge-base", "--is-ancestor", base, head)
    paths = git(repo, "diff", "--no-renames", "--name-only", "-z", base, head, "--").decode().split("\0")
    paths = sorted(p for p in paths if p)
    require(paths, "The branch has no changes")
    outside = [p for p in paths if not any(fnmatch.fnmatchcase(p, pattern) for pattern in task["allowed_paths"])]
    require(not outside, "Changed paths exceed the task scope: " + ", ".join(outside))
    return {"repo": str(repo), "repository": origin, "branch": branch,
            "head_sha": head, "base_sha": base, "base_ref": task["base_ref"], "changed_paths": paths}


def validate_review(review, task, state):
    require(review.get("version") == 1 and review.get("task_id") == task["task_id"], "Review is for another task")
    reviewer = review.get("reviewer")
    require(isinstance(reviewer, str) and reviewer.strip() and reviewer.strip().casefold() != task["builder"].strip().casefold(),
            "An independent reviewer is required")
    require(review.get("head_sha") == state["head_sha"] and review.get("base_sha") == state["base_sha"],
            "Review is stale")
    require(review.get("verdict") == "approved" and review.get("blockers") == [], "Review has not approved the change")
    require(isinstance(review.get("summary"), str) and review["summary"].strip(), "Review must explain its findings")


def external_paths(repo, paths):
    resolved = [p.resolve() for p in paths]
    require(len(set(resolved)) == len(resolved), "Task and evidence files must be distinct")
    for path in resolved:
        require(path != repo and repo not in path.parents, "Keep task and evidence files outside the repository")
    return resolved


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as stream:
        os.chmod(path, 0o600)
        json.dump(value, stream, indent=2)
        stream.write("\n")


def log_event(ledger, event):
    ledger.parent.mkdir(parents=True, exist_ok=True)
    with open(ledger, "a", encoding="utf-8") as stream:
        os.chmod(ledger, 0o600)
        stream.write(json.dumps(event, sort_keys=True) + "\n")


def run_check(repo, check, log_dir, index):
    stdout, stderr = log_dir / f"{index}.stdout", log_dir / f"{index}.stderr"
    started = time.monotonic()
    result = {"name": check["name"], "argv": check["argv"], "timeout_seconds": check["timeout_seconds"]}
    with open(stdout, "wb") as out, open(stderr, "wb") as err:
        os.chmod(stdout, 0o600)
        os.chmod(stderr, 0o600)
        try:
            proc = subprocess.Popen(check["argv"], cwd=repo, stdout=out, stderr=err,
                                    shell=False, start_new_session=(os.name == "posix"))
            try:
                code = proc.wait(timeout=check["timeout_seconds"])
                result.update(exit_code=code, outcome="passed" if code == 0 else "failed")
            except subprocess.TimeoutExpired:
                result.update(exit_code=None, outcome="timeout")
            finally:
                # Clean up the check's process group, including lingering children.
                if os.name == "posix":
                    try:
                        os.killpg(proc.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                elif proc.poll() is None:
                    proc.kill()
                proc.wait()
        except OSError as exc:
            err.write(str(exc).encode())
            result.update(exit_code=None, outcome="failed")
    result["duration_seconds"] = round(time.monotonic() - started, 3)
    for key, path in (("stdout", stdout), ("stderr", stderr)):
        result[key + "_log"] = str(path)
        result[key + "_sha256"] = digest(path.read_bytes())
    return result


def verify(repo, task, review, task_hash, review_hash, receipt_path):
    state = snapshot(repo, task)
    validate_review(review, task, state)
    log_dir = receipt_path.parent / (receipt_path.stem + ".logs") / uuid.uuid4().hex
    log_dir.mkdir(parents=True, mode=0o700)
    results = []
    for index, check in enumerate(task["checks"]):
        results.append(run_check(repo, check, log_dir, index))
        if results[-1]["outcome"] != "passed":
            break
    receipt = {"version": 1, "outcome": "BLOCK", "task_id": task["task_id"],
               "at": datetime.now(timezone.utc).isoformat(), "task_sha256": task_hash,
               "review_sha256": review_hash, "gate_sha256": digest(Path(__file__).read_bytes()),
               "snapshot": state, "checks": results}
    write_json(receipt_path, receipt)
    require(len(results) == len(task["checks"]) and all(r["outcome"] == "passed" for r in results),
            "A required check failed or did not complete; see the receipt logs")
    require(snapshot(repo, task) == state, "Repository changed while checks ran")
    return receipt


def check_receipt(repo, task, review, task_hash, review_hash, receipt_path):
    receipt, _ = load_json(receipt_path)
    require(receipt.get("version") == 1 and receipt.get("outcome") == "ALLOW_DRAFT", "No successful verification receipt")
    require(receipt.get("task_sha256") == task_hash and receipt.get("review_sha256") == review_hash,
            "Task or review changed after verification")
    require(receipt.get("gate_sha256") == digest(Path(__file__).read_bytes()), "Gate changed after verification")
    state = snapshot(repo, task)
    require(receipt.get("snapshot") == state, "Verification is stale for the current head or base")
    validate_review(review, task, state)
    results = receipt.get("checks")
    require(isinstance(results, list) and len(results) == len(task["checks"]), "Check evidence is missing")
    for result, expected in zip(results, task["checks"]):
        require(isinstance(result, dict) and all(result.get(k) == expected[k] for k in ("name", "argv", "timeout_seconds")),
                "Check evidence does not match the task")
        require(result.get("outcome") == "passed" and type(result.get("exit_code")) is int and result["exit_code"] == 0,
                "A required check did not pass")
        for key in ("stdout", "stderr"):
            path = Path(result.get(key + "_log", "")).resolve()
            require(repo not in path.parents and path.is_file(), "Check log is missing or inside the candidate repository")
            require(digest(path.read_bytes()) == result.get(key + "_sha256"), "Check log changed after verification")
    return receipt


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("verify", "check"))
    for name in ("repo", "task", "review", "receipt", "ledger"):
        parser.add_argument("--" + name, required=True, type=Path)
    args = parser.parse_args(argv)
    event = {"at": datetime.now(timezone.utc).isoformat(), "action": args.action, "outcome": "BLOCK"}
    ledger = None
    try:
        repo = args.repo.resolve()
        task_path, review_path, receipt_path, ledger = external_paths(repo, [args.task, args.review, args.receipt, args.ledger])
        task, task_hash = load_json(task_path)
        review, review_hash = load_json(review_path)
        validate_task(task)
        event["task_id"] = task["task_id"]
        if args.action == "verify":
            receipt = verify(repo, task, review, task_hash, review_hash, receipt_path)
            require(load_json(task_path)[1] == task_hash and load_json(review_path)[1] == review_hash,
                    "Task or review changed while checks ran")
            receipt["outcome"] = "ALLOW_DRAFT"
            write_json(receipt_path, receipt)
        else:
            receipt = check_receipt(repo, task, review, task_hash, review_hash, receipt_path)
        event.update(outcome="ALLOW_DRAFT", head_sha=receipt["snapshot"]["head_sha"], base_sha=receipt["snapshot"]["base_sha"])
    except (Blocked, OSError, ValueError, subprocess.SubprocessError) as exc:
        event["reason"] = str(exc)
    try:
        if ledger is not None:
            log_event(ledger, event)
    except OSError:
        event.update(outcome="BLOCK", reason="Could not write the audit ledger")
    print(json.dumps(event, sort_keys=True))
    return 0 if event["outcome"] == "ALLOW_DRAFT" else 1


if __name__ == "__main__":
    sys.exit(main())
