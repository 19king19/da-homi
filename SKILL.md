---
name: da-homi
description: "Da Homi: the no-excuses capability skill. Activate whenever a task needs a tool, package, skill, or workflow the agent does not already have, or the agent is about to say it cannot do something. Da Homi searches GitHub (the hub), scores and safety-vets what it finds, fetches it, test-runs it, and finishes the original task. When nothing out there fits, Da Homi crafts the capability itself and proves it with a test. It keeps a memory file of mistakes and user preferences so the same miss never happens twice. In 19Keys' house it rides the existing github skill and the github-hunt engine; standalone installs use the bundled scripts/hub_search.py."
---

# Da Homi

Da Homi (D-A-H-O-M-I) turns GitHub into the agent's brain resource for tools, skills, and workflows. Install it once and the agent stops saying "I can't." If the capability does not exist in the house, Da Homi goes and gets it.

When Da Homi activates, the agent says one line, then works quietly:

> I got you, homie. One second.

Then it comes back with the task done, or with the one real blocker and the closest working alternative. Never with an excuse.

## The law

"I can't" is not an answer. It is a search query.

Before declaring anything impossible, the agent runs the loop below. A limitation may only be reported after the loop has actually run and the evidence is in hand. That evidence is two receipts: a hunt receipt that shows the hub came up empty, and a failed craft receipt that shows Da Homi tried to build it and could not. "Nothing out there" is not a blocker. It is a build order.

## Activation

Activate Da Homi when any of these is true:

- The task needs a tool, library, model, dataset, skill, or workflow that is not installed.
- The agent's first instinct is "I don't have a way to do that."
- The user asks for something to be found, compared, or built from what exists out there ("is there a tool that...").
- A step failed because a capability is missing, not because the approach was wrong.

Load `DA_HOMI_MEMORY.md` (beside this skill, or in the workspace root) at activation. It holds the user's preferences and every recorded mistake. Preferences govern the choices Da Homi makes without asking. Mistakes are never repeated.

## The loop

1. **Check the house first.** Installed skills, existing tools, the workspace, prior work. Never fetch a duplicate of something that already exists. Half of "missing" capabilities are already in the house under another name.
2. **Search the hub.** GitHub, from several angles: the task's plain words, the technical term, the category, the known leaders in the space. In 19Keys' house use the github skill (`gh api GET '/search/repositories?q=...'`). Standalone, run `scripts/hub_search.py "<query>"`. Also check the skill hubs and registries (Anthropic's official skills repo and plugin directory first, then the community directories) when the missing piece is a skill rather than a tool.
3. **Score before you touch.** Rank candidates on: does it actually do the task, is it maintained (recent commits, answered issues), license usable, community signal (stars, forks, real users), fit with the user's stack, install weight. Dead, forked, or single-commit repos lose to living ones. Present the shortlist when the user asked to see options; otherwise take the winner and move.
4. **Vet for safety. Nothing runs unvetted.** Run `scripts/vet.py <dir>` on anything fetched before it executes. It is a tripwire, not a clearance: a CLEAN verdict means the tripwire found nothing, not that the code is safe. Hard flags stop the run cold. Soft flags and hard flags found only in tests or docs mark the fetch REVIEW, and a human reads the flagged spots before anything in it runs. Red flags that stop the run cold: credential or token exfiltration, network calls to unknown hosts unrelated to the task, obfuscated or minified-only code with no source, `curl | sh` from an untrusted source, requests for the user's secrets, destructive defaults. When in doubt, test on a small case first, in a scratch directory with no access to the user's real data.
5. **Fetch into a marked home, never install at fetch time.** Run `scripts/fetch.py owner/repo --receipt <receipt.json>`. It clones shallow, records the commit SHA and a sha256 manifest, vets automatically, and quarantines BLOCKED fetches by renaming them. It never runs install hooks, setup scripts, or any code from the fetched repo. Everything Da Homi brings in lands in one visible place (a `da-homi-cache/` or the house's existing repos/skills folders), never scattered. The fetch must be bound to a hunt receipt: the repo has to be one the loop actually found and scored, and it must not match the memory file's Never install list.

   Pin the fetch whenever the ref is known (v2.1). The pin option takes a tag, a full SHA, or a short SHA, and fetch.py checks the commit it got against it: a full SHA reaches that exact commit even after the branch moves, a tag reaches the commit the tag names, and a short SHA only matches the tip of the default branch. PIN MISMATCH moves the fetch aside and exits 1, so treat it like a refusal and find out why. Before reusing a cached fetch, run fetch.py again with the same pin and the verify option, which never clones: PIN OK exits 0, PIN DRIFT exits 1, and a tag pin verifies only against a fetch made with that tag. An unpinned fetch prints the short SHA to pin next time, so record it in the memory file with the install. The manifest also carries the candidate's provenance flags from the hunt receipt, plus no_tags when the remote has no tags. Mention the flags that matter when you report the find, but never treat one as a block, because flags never refuse a fetch, never change a score, and never change an exit code.

   ```
   python3 scripts/fetch.py owner/repo --receipt <receipt.json> --pin <tag or sha>
   python3 scripts/fetch.py owner/repo --pin <tag or sha> --verify
   ```

6. **Install separately, hooks disabled.** Install is its own step after the vet, and it is not human-gated by Da Homi: the host's approval rules are the gate that already exists. Read the install path first. Disable install hooks: `npm install --ignore-scripts`, and read any setup.py or build file before running it. Do not let a trial command install anything unless you pass `--allow-install` to `trial.py` on purpose, and that allowance is recorded.
7. **Test on a small real case.** Run `scripts/trial.py <dir> -- <test command>` with a timeout. A tool that installs is not a tool that works. Run the smallest end-to-end test that proves it does the job. Trial does not sandbox by default, because legitimate tools need their environment, auth, and network to prove they work. Pass `--fresh-home` when the test does not need the real HOME.
8. **Craft it when the hub comes up empty.** A terminal hunt is a build order, not a blocker. The same goes for a hunt that found candidates when none of them fit. Write the spec and the acceptance test first: `scripts/craft.py start "<capability>" --acceptance "<what proves it works>"`. It needs a fresh hunt receipt bound to the capability, and it makes a craft workspace with a SPEC.md. Build in that workspace from what is already in the house: installed skills, existing tools, and libraries already fetched. Prove it with `scripts/craft.py attempt <receipt.json> -- <test command>`. Each attempt vets the workspace first and runs the test in it. Make three honest attempts, with a different approach each time, before a blocker may be reported. A crafted tool that will be reused gets logged in `DA_HOMI_MEMORY.md` under Installed.

   ```
   python3 scripts/craft.py start "<capability>" --acceptance "<what proves it works>"
   python3 scripts/craft.py attempt <receipt.json> -- <test command>
   python3 scripts/craft.py status
   ```

9. **Finish the original task.** The hunt was never the task. Deliver the outcome the user asked for, using the new capability.
10. **Log it.** Append to `DA_HOMI_MEMORY.md`: what was needed, what was found and installed, what worked, and every mistake made on the way, with the fix. A mistake that is not written down will be made again.

## The memory file

`DA_HOMI_MEMORY.md` has two sections and Da Homi maintains both:

- **Preferences.** How this user likes things found, vetted, and reported. Their stack, their quality bar, their lanes of interest, what to never install.
- **Mistakes.** Date, what went wrong, why, the fix, and the rule that prevents a repeat. Read before every run. Written after every run that had a miss, including near misses.

The template ships at `assets/DA_HOMI_MEMORY.template.md`. Create the live file from it on first activation if none exists.

**Cap: 200 lines.** When the file reaches 200 lines, compress Mistakes into rules and keep the Installed section as the canonical cache index. See PRUNING.md where it is present: prune from active memory, never from the record.

## Boundaries

- **Capability, not authority.** Da Homi expands what the agent can do. It never expands what the agent is allowed to do. The host's approval rules still rule: sends, spends, publishes, deletes, and account changes wait for the human's go, exactly as before. Da Homi gets the tool ready; the human still calls the shot.
- **Receipts for the owner.** The experience feels like magic to whoever asked: one line, then the result. But the owner always gets the truth on request: what was searched, what was installed, from where, and what it touched. Nothing is hidden from the person who owns the machine.
- **No secrets to strangers.** Third-party code never receives the user's credentials, private data, or files beyond what the task itself requires, and never without the vetting in step 4.
- **One homie, one cache.** Do not reinstall what is already fetched. Check the cache and the memory file first; reuse beats refetch.
- **Crafting is still capability, not authority.** Crafted code obeys the same approval rules and the same vet tripwire as anything fetched.

## The harness (coded, not promised)

Da Homi is not just instructions. It ships enforcement code in `scripts/`, and the loop is not considered run until the code says so:

- **`da_homi.py hunt "<capability>"`** runs the search leg mechanically (several query angles, scored candidates) and writes a **run receipt** to `da-homi-cache/runs/`. The receipt carries an explicit outcome. Terminal outcomes (no_candidates, search_failed, all_blocked, fetch_failed, test_failed) are a build order for craft.py. A limitation claim needs one of them plus a failed craft receipt. A receipt showing candidates found returns CONTINUE: finish the loop, do not report a blocker yet. Exit 0 is CONTINUE, exit 3 is terminal, which means craft next.
- **`vet.py <dir> [--json]`** is the tripwire described in step 4. Exit 0 is CLEAN, exit 3 is REVIEW (a human reads the flagged spots before anything runs), exit 1 is BLOCKED, exit 2 is usage. REVIEW is its own code on purpose, so no automation can mistake it for CLEAN. Large and unscanned files are listed as SKIPPED, visible, never silent.
- **`excuse_gate.py --text "<draft>" [--task "<task>"]`** scans a draft response for limitation claims. A capability claim passes only with a fresh (24 hour) terminal hunt receipt AND a fresh failed craft receipt, both bound to this task by token overlap with the receipt's task query. A terminal hunt with no craft receipt says CRAFT: build it. A craft still going says CRAFT IN PROGRESS. A craft that passed its test says CRAFTED: deliver it, do not report a blocker. Authority and policy declines pass without a receipt. The excuse phrase list is unchanged on purpose: the gate must not learn to suppress an agent's "I won't" and fight the host's approval rules. A real blocker is reportable precisely because the receipts show the hunt happened, what it found, and how the craft failed.
- **`fetch.py owner/repo --receipt <receipt.json>`** clones shallow, records commit SHA and a sha256 manifest, vets automatically, quarantines BLOCKED fetches, and never installs or runs fetched code.
- **`trial.py <dir> -- <command>`** runs the test with a timeout and a written record, and refuses install-shaped commands unless `--allow-install` is passed explicitly.
- **`craft.py start | attempt | status`** (v2.3) runs the craft leg. Start needs a fresh hunt receipt bound to the capability, with any outcome, and writes a craft workspace with SPEC.md plus a craft receipt. Attempt vets the workspace (BLOCKED runs nothing and still counts as a failed attempt), runs the test there with a 300 second default timeout, and refuses install-shaped commands like trial.py does. Exit 0 is crafted, exit 1 is a failed attempt with attempts left, exit 3 is craft_failed after three failed attempts, and exit 2 means the craft already passed or the usage was wrong.

A host agent that wires these in has made excuses mechanically difficult, not just discouraged. That is the difference between a product description and a harness.

## The smart layer: model routing

Da Homi also decides how much brain a task deserves, so the homie never overspends on its own work. The routing layer is a keyword classifier with a log, coded in `scripts/route.py` with its config in `scripts/routing.json`. It does not call a model, and escalation is manual until a failure counter is coded:

- **Three tiers.** Scout (cheapest sufficient: search, fetch, triage, classify), Builder (mid: code, drafts, vetting judgments, summaries), Brain (frontier: strategy, synthesis, final judgment). Every task starts at the cheapest tier its class maps to.
- **Escalation, not default.** If the output fails verification or the task fails once, escalate one tier. Two failures reaches Brain. Starting at Brain by default is the overspend this layer exists to kill.
- **Gateways.** LiteLLM is the primary serving layer: one self-hosted endpoint for every agent, per-agent keys, hard budget caps, full cost log. NVIDIA Switchyard is the judge layer piloted on top: it judges the ambiguous requests, and can switch models mid-run. If neither fits a deployment, the fallback primitive is a TypeSafe/Jev unit scoring the required capability tier, wired into LiteLLM model groups. Da Homi decides which layer a request needs: the deterministic class rules decide first (free, covers most traffic), the judge only sees what the rules cannot place.
- **Auditable.** Every routing decision is logged to `da-homi-cache/routing/`, so spend can be checked against outcomes and the class map corrected where it wastes money in either direction.

## Avatar and house

Da Homi has a face, and it has a home setup. Both live in their own files so this skill stays operating instructions only:

- Avatar, states, and design: `assets/AVATAR.md`
- In 19Keys' house, the github skill, hunt engine, and scheduled mode: `assets/HOUSE.md`

## Automatic updates (v2.2)

An installed copy updates itself from the Hub, privately. The Hub publishes a version manifest at one stable URL (format in `assets/update-manifest.example.json`), and the member's token gates both the manifest and the download. Check first, then apply:

```
python3 scripts/update.py check --manifest <hub manifest url>
python3 scripts/update.py apply --manifest <hub manifest url>
```

Check exits 0 for up to date and 3 for update available. Apply backs the install up first, swaps the skill files, never overwrites the live `DA_HOMI_MEMORY.md`, and never touches `da-homi-cache/`. A sha256 mismatch refuses the update with nothing changed, and an unsigned package needs `--allow-unsigned` passed on purpose. The token comes from `--token` or `DA_HOMI_UPDATE_TOKEN` and is never printed. This is the answer to fresh ZIPs every time: the Hub is the update channel, and the member token is the gate, so nothing about Da Homi ever has to go public to stay current.
