#!/usr/bin/env python3
"""Behavior tests for PR evidence against real temporary Git repositories."""
import contextlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import pr_gate


class PullRequestGateTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.repo = self.root / "repo"
        self.repo.mkdir()
        self.git("init", "-b", "main")
        self.git("config", "user.name", "Gate Test")
        self.git("config", "user.email", "test@example.invalid")
        self.git("remote", "add", "origin", "https://github.com/example/project.git")
        (self.repo / "src").mkdir()
        (self.repo / "src/value.txt").write_text("old")
        self.commit("base")
        self.base = self.git("rev-parse", "HEAD")
        self.git("checkout", "-b", "agent/change")
        (self.repo / "src/value.txt").write_text("new")
        self.commit("change")
        self.head = self.git("rev-parse", "HEAD")
        self.task_path = self.root / "task.json"
        self.review_path = self.root / "review.json"
        self.receipt_path = self.root / "receipt.json"
        self.ledger_path = self.root / "ledger.jsonl"
        self.task = {"version": 1, "task_id": "change-value", "goal": "Update the value",
                     "authority": "Test coordinator assignment", "repository": "example/project",
                     "base_branch": "main", "base_ref": "refs/heads/main", "builder": "builder",
                     "allowed_paths": ["src/*"], "checks": [{"name": "value behavior",
                         "argv": [sys.executable, "-c", "from pathlib import Path; assert Path('src/value.txt').read_text() == 'new'"],
                         "timeout_seconds": 10}]}
        self.review = {"version": 1, "task_id": "change-value", "reviewer": "reviewer",
                       "head_sha": self.head, "base_sha": self.base, "verdict": "approved",
                       "blockers": [], "summary": "The requested value changes without unrelated changes."}
        self.save()

    def tearDown(self):
        self.temp.cleanup()

    def git(self, *args):
        result = subprocess.run(["git", "-C", str(self.repo), *args], check=True,
                                capture_output=True, text=True)
        return result.stdout.strip()

    def commit(self, message):
        self.git("add", ".")
        self.git("commit", "-m", message)

    def save(self):
        self.task_path.write_text(json.dumps(self.task))
        self.review_path.write_text(json.dumps(self.review))

    def run_gate(self, action="verify"):
        output = io.StringIO()
        args = [action, "--repo", str(self.repo), "--task", str(self.task_path),
                "--review", str(self.review_path), "--receipt", str(self.receipt_path),
                "--ledger", str(self.ledger_path)]
        with contextlib.redirect_stdout(output):
            code = pr_gate.main(args)
        return code, json.loads(output.getvalue())

    def verified(self):
        code, event = self.run_gate()
        self.assertEqual(code, 0, event)
        return json.loads(self.receipt_path.read_text())

    def blocked(self, action="verify", reason=None):
        code, event = self.run_gate(action)
        self.assertEqual(code, 1, event)
        self.assertEqual(event["outcome"], "BLOCK")
        if reason:
            self.assertIn(reason, event.get("reason", ""))
        return event

    def test_real_checks_and_revalidation_succeed(self):
        receipt = self.verified()
        self.assertEqual(receipt["snapshot"]["head_sha"], self.head)
        self.assertEqual(receipt["checks"][0]["exit_code"], 0)
        self.assertEqual(self.run_gate("check")[0], 0)
        self.assertEqual(len(self.ledger_path.read_text().splitlines()), 2)

    def test_actual_failed_command_blocks_and_keeps_output(self):
        self.task["checks"][0]["argv"] = [sys.executable, "-c", "print('behavior failed'); raise SystemExit(7)"]
        self.save()
        self.blocked(reason="required check failed")
        receipt = json.loads(self.receipt_path.read_text())
        self.assertEqual(receipt["checks"][0]["exit_code"], 7)
        self.assertIn("behavior failed", Path(receipt["checks"][0]["stdout_log"]).read_text())
        self.blocked("check", "No successful")

    def test_timeout_blocks(self):
        self.task["checks"][0].update(argv=[sys.executable, "-c", "import time; time.sleep(3)"], timeout_seconds=1)
        self.save()
        self.blocked()
        self.assertEqual(json.loads(self.receipt_path.read_text())["checks"][0]["outcome"], "timeout")

    @unittest.skipUnless(sys.platform != "win32", "Process groups require POSIX")
    def test_check_cleanup_stops_lingering_child(self):
        marker = self.root / "child-result.txt"
        child = "import time; from pathlib import Path; time.sleep(0.5); Path(" + repr(str(marker)) + ").write_text('late')"
        command = "import subprocess, sys, time; subprocess.Popen([sys.executable, '-c', " + repr(child) + "]); time.sleep(0.05)"
        self.task["checks"][0]["argv"] = [sys.executable, "-c", command]
        self.save()
        self.verified()
        time.sleep(0.6)
        self.assertFalse(marker.exists(), "A child process survived the check")

    def test_stale_head_rejects_previous_receipt(self):
        self.verified()
        self.git("commit", "--allow-empty", "-m", "new head")
        self.blocked("check", "stale")

    def test_changed_base_rejects_previous_receipt(self):
        self.verified()
        self.git("checkout", "main")
        (self.repo / "base.txt").write_text("base advanced")
        self.commit("base moved")
        self.git("checkout", "agent/change")
        self.blocked("check")

    def test_dirty_working_tree_blocks(self):
        (self.repo / "src/value.txt").write_text("uncommitted")
        self.blocked(reason="dirty")

    def test_untracked_file_blocks(self):
        (self.repo / "extra.txt").write_text("unexpected")
        self.blocked(reason="dirty")

    def test_out_of_scope_configuration_blocks(self):
        (self.repo / ".github").mkdir()
        (self.repo / ".github/CODEOWNERS").write_text("* @builder")
        self.commit("change protection owners")
        self.blocked(reason=".github/CODEOWNERS")

    def test_renamed_source_path_is_checked_as_well_as_destination(self):
        self.git("mv", "src/value.txt", "src/renamed.txt")
        self.commit("rename")
        self.task["allowed_paths"] = ["src/renamed.txt"]
        self.save()
        self.blocked(reason="src/value.txt")

    def test_deleted_path_is_checked(self):
        self.git("rm", "src/value.txt")
        self.commit("delete")
        self.task["allowed_paths"] = ["docs/*"]
        self.save()
        self.blocked(reason="src/value.txt")

    def test_empty_check_list_blocks(self):
        self.task["checks"] = []
        self.save()
        self.blocked(reason="real check")

    def test_unconstrained_scope_blocks(self):
        self.task["allowed_paths"] = ["**/*"]
        self.save()
        self.blocked(reason="Unconstrained")

    def test_missing_review_blocks(self):
        self.review_path.unlink()
        self.blocked()

    def test_self_review_blocks(self):
        self.review["reviewer"] = " BUILDER "
        self.save()
        self.blocked(reason="independent reviewer")

    def test_stale_review_blocks(self):
        self.review["head_sha"] = self.base
        self.save()
        self.blocked(reason="Review is stale")

    def test_unresolved_review_blocks(self):
        self.review["blockers"] = ["Does not meet the request"]
        self.save()
        self.blocked(reason="not approved")

    def test_changed_task_rejects_receipt(self):
        self.verified()
        self.task["goal"] = "Something else"
        self.save()
        self.blocked("check", "Task or review changed")

    def test_changed_review_rejects_receipt(self):
        self.verified()
        self.review["summary"] = "Revised opinion"
        self.save()
        self.blocked("check", "Task or review changed")

    def test_missing_and_tampered_logs_block(self):
        receipt = self.verified()
        log = Path(receipt["checks"][0]["stdout_log"])
        log.write_text("altered result")
        self.blocked("check", "log changed")
        log.unlink()
        self.blocked("check", "log is missing")

    def test_missing_check_evidence_blocks(self):
        receipt = self.verified()
        receipt["checks"] = []
        self.receipt_path.write_text(json.dumps(receipt))
        self.blocked("check", "Check evidence is missing")

    def test_checks_mutating_repository_block(self):
        self.task["checks"][0]["argv"] = [sys.executable, "-c", "from pathlib import Path; Path('src/value.txt').write_text('mutated')"]
        self.save()
        self.blocked(reason="dirty")
        self.assertEqual(json.loads(self.receipt_path.read_text())["outcome"], "BLOCK")

    def test_checks_changing_task_block(self):
        self.task["checks"][0]["argv"] = [sys.executable, "-c", "from pathlib import Path; Path(" + repr(str(self.task_path)) + ").write_text('{}')"]
        self.save()
        self.blocked(reason="changed while checks ran")
        self.assertEqual(json.loads(self.receipt_path.read_text())["outcome"], "BLOCK")

    def test_wrong_origin_blocks(self):
        self.git("remote", "set-url", "origin", "https://github.com/another/project.git")
        self.blocked(reason="assigned repository")

    def test_base_branch_blocks(self):
        self.git("checkout", "main")
        self.blocked(reason="separate branch")

    def test_detached_head_blocks(self):
        self.git("checkout", "--detach", self.head)
        self.blocked()

    def test_in_repo_evidence_blocks(self):
        self.receipt_path = self.repo / "receipt.json"
        self.blocked(reason="outside the repository")

    def test_origin_normalization(self):
        for url in ("git@github.com:example/project.git", "ssh://git@github.com/example/project.git", "https://github.com/example/project"):
            self.assertEqual(pr_gate.canonical_origin(url), "example/project")
        with self.assertRaises(pr_gate.Blocked):
            pr_gate.canonical_origin("https://token@github.com/example/project.git")


if __name__ == "__main__":
    unittest.main()
