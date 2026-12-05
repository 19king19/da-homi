# Preparing verified pull requests

## Contents

1. Purpose and authority.
2. Roles and workflow.
3. Task and review records.
4. Running the gate.
5. Opening and verifying a draft.
6. Qualification and rollout.
7. Limits and sources.

## Purpose and authority

A pull request proposes a change to a shared project. Opening one does not merge it. This workflow prepares agents to open useful drafts for tasks that already authorize that action.

The task defines the repository, permitted paths, expected result, and verification commands. A gate pass never supplies missing authority. Preserve all existing user, host, and repository restrictions. Do not infer permission to merge, release, change access, weaken checks, or deploy.

## Roles and workflow

The coordinator translates the assigned goal into a bounded task and owns the task record. The builder makes the change on a separate branch. A verifier runs the required checks. A reviewer independently reads the original task, actual diff, and verification evidence. The publisher checks the current GitHub state, opens the draft through the approved tool, and reads the result back.

One agent may coordinate and publish, but the builder must not write its own review. A second agent using the same GitHub identity provides a separate reasoning pass. It does not create a second GitHub identity or satisfy a required platform approval.

Use a separate checkout per task when work could conflict. Keep the original task and evidence outside the candidate checkout. Never commit private task context, access tokens, personal data, or raw logs to a public repository.

## Task and review records

The coordinator supplies a task document like this. Replace the example with the actual authorized scope. Prefer exact file paths for a small change.

```json
{
  "version": 1,
  "task_id": "assigned-task-001",
  "goal": "Describe the behavior the user requested.",
  "authority": "Record the user instruction or existing authority that permits this draft.",
  "repository": "owner/project",
  "base_branch": "main",
  "base_ref": "refs/remotes/origin/main",
  "builder": "builder-agent",
  "allowed_paths": ["scripts/example.py", "tests/test_example.py"],
  "checks": [
    {
      "name": "project-tests",
      "argv": ["python3", "-m", "unittest", "discover", "-s", "tests", "-v"],
      "timeout_seconds": 300
    }
  ]
}
```

For Da Homi behavior changes, the full test command is `python3 -m unittest discover -s tests -v`. The host sets `PYTHONDONTWRITEBYTECODE=1` if it wants to avoid Python cache files. Other projects need checks appropriate to their own behavior. A command that only prints a success message is not meaningful verification.

The reviewer records the actual reviewed head and base commits:

```json
{
  "version": 1,
  "task_id": "assigned-task-001",
  "reviewer": "reviewer-agent",
  "head_sha": "REPLACE_WITH_ACTUAL_HEAD_SHA",
  "base_sha": "REPLACE_WITH_ACTUAL_BASE_SHA",
  "verdict": "approved",
  "blockers": [],
  "summary": "Explain the actual scope, behavior, evidence, and remaining limitations reviewed."
}
```

An empty blocker list is valid only after the review actually occurred. The reviewer owns this record. A different name in JSON is not proof of identity. The host must preserve the separation of roles and control who can write these records.

## Running the gate

Use a reviewed copy of the gate owned by the coordinator or trusted runner. A candidate must not verify itself with a gate it can freely alter. The first change that introduces this gate requires direct independent inspection before its copy can be used.

The paths below are examples outside the candidate checkout. Run in a task environment with only the files, network access, and credentials the checks require. The gate invokes the configured commands; it is not a sandbox for candidate code.

```bash
python3 /trusted/pr_gate.py verify \
  --repo /work/project \
  --task /evidence/task.json \
  --review /evidence/review.json \
  --receipt /evidence/receipt.json \
  --ledger /evidence/ledger.jsonl
```

`verify` observes real command results and binds them to the task, review, changed paths, branch, head, and base. It blocks an incorrect repository, an empty change, a dirty tree, changes outside scope, missing or failed checks, missing or self review, stale review, and changes made during verification. It writes evidence and a ledger event. Exit zero and `ALLOW_DRAFT` permit the next step only within the task's existing authority.

Immediately before the external action, recheck the receipt:

```bash
python3 /trusted/pr_gate.py check \
  --repo /work/project \
  --task /evidence/task.json \
  --review /evidence/review.json \
  --receipt /evidence/receipt.json \
  --ledger /evidence/ledger.jsonl
```

Rechecking rejects stale code or base state, changed task or review records, failed results, and missing or changed command logs. It does not rerun successful commands on an unchanged snapshot. When anything material changes, obtain a fresh review and run verification again.

The caller must refresh and inspect the remote base and head before publishing. The local gate does not contact GitHub, authenticate the review, or know whether a remote branch moved. Do not treat a stale local tracking branch as current remote evidence.

## Opening and verifying a draft

1. Read the current remote base and compare its commit with the receipt. Stop and refresh verification if it moved.
2. Push only the verified task branch. Read back its remote head and ensure the SHA matches the verified commit. If the approved connector creates a different commit object, fetch and verify that exact commit again before claiming it passed.
3. Search for an existing pull request for this task branch. Reuse it rather than creating a duplicate.
4. Open the pull request as a draft through the approved GitHub connector or authenticated CLI. Supply the problem, change, actual verification, independent review, limitations, and recovery method.
5. Read the pull request back. Confirm the repository, URL, base branch, head branch, head SHA, draft status, and changed files.
6. Inspect GitHub checks for the current head. Report pending, missing, skipped, cancelled, and failed states accurately. A local test pass is separate from a GitHub workflow pass.
7. Give the user the actual pull request link and a plain explanation of what is ready and what remains.

A blocked task can still be handed to a person for diagnosis. It must not be labeled verified, and this gate does not authorize publishing an unverified draft. Follow any explicit task authority that separately permits sharing unfinished work.

## Qualification and rollout

Trust applies to a particular agent, repository, task type, and action. Demonstrate the complete workflow on a bounded real task, then qualify each additional class of work with representative examples.

The minimum evidence for this workflow includes a useful change, real checks, a separate review, a verified draft URL, and successful refusal of deliberate failure cases. The regression suite exercises failed commands, stale evidence, scope violations, and invalid reviews. Passing these cases demonstrates the tested gate behavior. It does not prove every agent can safely change every project.

Opening bounded drafts can be delegated once that task class is demonstrated and the necessary access is verified. Readiness for broader unattended work also requires the host and GitHub to enforce the boundaries:

1. Give the agent only the repository access and tool actions it needs. Restrict main branch writes and merges separately from task branch writes.
2. Require the `Agent PR tests` check and the intended reviews in GitHub rules. Require a current base or a merge queue where appropriate.
3. Dismiss stale approvals or require review of the latest push. Resolve blocking review conversations.
4. Prevent the agent identity from bypassing or weakening the rules. Protect gate code, workflow configuration, and ownership rules from unilateral changes.
5. Use a trusted runner to own the task, review records, gate, and evidence. If all of these are writable by the candidate, they are auditable records, not a security boundary.
6. Confirm the controls with observed checks and denied forbidden actions in an appropriate test environment. Do not probe destructive actions on production.

Creating a workflow file does not make its checks mandatory. A repository owner must apply the required GitHub settings using an authorized administration tool. Do not attempt to route around an integration permission denial. This procedure adds no automatic merge or deployment operation.

Installed HOMI copies only receive repository changes through their normal accepted update process. A draft proposal is not an installed capability. Do not report that every agent was updated until the actual installations and configured tools have been verified.

## Limits and sources

The gate is a local procedural control. It detects the tested mistakes when the documented trusted host process is followed. It does not stop direct API calls, forged records by a privileged actor, malicious commands, or remote races. GitHub protections and host permissions provide separate enforcement.

The GitHub behavior described here was checked against official documentation:

1. [Pull requests and draft status](https://docs.github.com/en/pull-requests/reference/pull-requests).
2. [Required checks, reviews, and bypass permissions](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches).
3. [Approvals and review identity](https://docs.github.com/en/pull-requests/how-tos/review-pull-requests/approving-a-pull-request-with-required-reviews).
