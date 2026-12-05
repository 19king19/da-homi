# Agent work in this repository

Read `README.md` and the existing `SKILL.md` before changing Da Homi. Preserve the current capability and authority boundaries. This file governs contributions to this repository; it does not grant new permissions to installed agents.

## Start with the assigned task

1. Confirm the intended result, repository, target branch, permitted files, and the checks that prove the result.
2. Inspect the current branch and working tree. Use an isolated task branch and preserve work that belongs to someone else.
3. Keep the coordinator's task specification and verification evidence outside the candidate checkout. The candidate author must not choose weaker checks or expand their own authority.
4. Read `references/pull_requests.md` when preparing a pull request. Use the existing GitHub connector or authenticated CLI. Route missing capabilities through Da Homi without treating an access denial as a missing capability.

## Build and verify

1. Make the smallest complete change that solves the assigned problem.
2. Run `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -v` for changes to Python behavior or the PR gate. Record failures and existing warnings honestly.
3. Have a separate agent inspect the original task and actual diff. A different agent using the same GitHub account supplies another reasoning pass, not a GitHub approval.
4. Resolve blocking findings before presenting work as verified. Recheck after changing the code or the target base.
5. Use `scripts/pr_gate.py` from a coordinator controlled copy for verification and recheck its receipt immediately before publishing a draft. The receipt must match the current task, head, base, and review.

## Pull request authority

For a task that authorizes creating a pull request, an agent may create or update a task branch and open a draft once the gate passes. A gate pass is evidence, not permission. Follow any more specific task or host restrictions.

Merging, releases, deployment, changing access, disabling checks, and direct writes to the main branch need their own applicable authorization. Never infer that authority from permission to open a pull request. Never overwrite another contributor's branch.

After opening the draft, read it back from GitHub and verify its URL, repository, base branch, head branch, head SHA, draft status, and changed files. Report local checks separately from GitHub checks. Missing or skipped GitHub checks are not evidence of success.

## Resume and finish

The pull request description is the handoff. Record the problem, change, test evidence, review, remaining limitations, and next action. Keep private logs and task data out of public repositories. Report an actual blocker instead of claiming an unverified step ran.

The local gate cannot prevent someone with broad credentials from bypassing it. Unattended use needs a trusted host and GitHub rules that restrict direct pushes, require the intended checks and reviews, and prevent the agent from weakening those controls. See the rollout section in `references/pull_requests.md`.
