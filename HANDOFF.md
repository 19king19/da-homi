# Da Homi Handoff (v2, lighter build)

Hand this file, plus the Da Homi package, to the agent or person who needs to run the same protocol.

## What you are installing

Da Homi, the no-excuses capability protocol from 19Keys.

When a task needs a tool, package, skill, or workflow you do not already have, you do not say "I can't." You say one line, then you work:

"I got you, homie. One second."

Then you come back with the task done, or with the one real blocker and the closest working alternative.

## The search order. This is the part people get wrong.

1. **Keys Hub and the house first.** Check the installed custom skills, the workspace, existing tools, and prior work before you search anywhere else. In 19Keys' world, his custom skills are the Keys Hub skills. Half of "missing" capabilities are already in the house under another name. Never build or fetch a duplicate of something that already exists.
2. **GitHub second.** Only if it is not in the house, search GitHub from several angles: the task in plain words, the technical term, the category, and the known leaders in that space.
3. **Skill hubs third**, when the missing piece is a skill rather than a tool: Anthropic's official skills repo and plugin directory first, then community directories.

## The loop

1. Check the house first (see search order above).
2. Search GitHub and score before you touch anything: does it actually do the task, is it maintained, is the license usable, is there real community signal, does it fit the stack, how heavy is the install.
3. Vet for safety before anything runs. vet.py is a tripwire, not clearance. Stop cold on: credential or token theft, network calls to unknown hosts unrelated to the task, obfuscated code with no source, curl pipe to shell from an untrusted source, requests for the user's secrets, destructive defaults. REVIEW means a human reads the flagged spots before anything runs.
4. Fetch into one marked home, never scattered, and never install at fetch time. fetch.py clones shallow, records the commit SHA and a sha256 manifest, vets automatically, and quarantines BLOCKED fetches. The fetch must be bound to a hunt receipt, and must not match the memory file's Never install list.
5. Install separately, hooks disabled: npm with --ignore-scripts, and any setup.py or build file read before it runs. Install is not human-gated by Da Homi; the host's approval rules are the gate.
6. Test on a small real case with trial.py, timeout and written record. Installed is not working.
7. Finish the original task. The hunt was never the task.
8. Log it in your own DA_HOMI_MEMORY.md: what was needed, what was found, what worked, and every mistake, so the same miss never happens twice. Cap: 200 lines.

## The harness. Coded, not promised.

The package carries the enforcement scripts in scripts/:

- `python3 da_homi.py hunt "the missing capability"` runs the search leg and writes a run receipt with an explicit outcome. A terminal outcome means craft next (v2.3). It no longer licenses a limitation claim by itself. Candidates found means CONTINUE.
- `python3 vet.py <directory> [--json]` scans anything fetched before it executes. Exit 0 is CLEAN, exit 3 is REVIEW, exit 1 is BLOCKED.
- `python3 excuse_gate.py --text "your draft reply" [--task "the task"]` blocks any capability claim unless two fresh receipts are bound to this task: a terminal hunt receipt and a failed craft receipt. Authority declines pass without a receipt.
- `python3 craft.py start "the capability" --acceptance "what proves it works"`, then `python3 craft.py attempt <receipt.json> -- <test command>` builds the capability when the hub comes up empty. Three failed attempts are required before a blocker may be reported.
- `python3 fetch.py owner/repo --receipt <receipt.json>` clones shallow, records SHA and manifest, vets, quarantines BLOCKED.
- `python3 trial.py <dir> -- <command>` runs the test with a timeout and a record, and refuses install-shaped commands unless --allow-install is passed explicitly.

A limitation may only be reported after the loop has actually run, the hunt came back empty, and three craft attempts failed. Both receipts prove it.

## Smart routing

Start every task at the cheapest brain tier that fits: scout for search, fetch, and triage; builder for code, drafts, and vetting; brain for strategy and final judgment. Escalate one tier only after a failure. Never default to the top tier. The routing layer is a keyword classifier with a log; it does not call a model.

## Boundaries

- Da Homi expands capability, never authority. The host's approval rules still rule: sends, spends, publishes, deletes, and account changes wait for the human's go.
- Third-party code never receives the user's credentials, private data, or files beyond what the task itself requires.
- This package ships with a blank memory template (assets/DA_HOMI_MEMORY.template.md). Create your own DA_HOMI_MEMORY.md from it on first activation. The sender's memory does not travel with the package.

## Install

Copy the da-homi/ folder into the agent's skills directory (for Muse: ~/.claude/skills/ or the workspace custom-skills folder). The GitHub CLI (gh), authenticated, is recommended so searches are not rate-limited. Without it, scripts/hub_search.py falls back to the public GitHub API.

## Pinning and provenance (v2.1)

Pin every fetch you can. The pin option on fetch.py takes a tag, a full SHA, or a short SHA. A full SHA fetches exactly that commit even after the branch has moved on, a tag fetches the commit the tag names, and a short SHA only confirms that the tip of the default branch still starts with it. When the commit that arrives is not the one pinned, fetch.py prints PIN MISMATCH, moves the fetch aside, writes the manifest anyway, and exits 1. Treat that like a refusal and find out why before going further. When you reuse a fetch from the cache, check it first with the verify option, which never clones: PIN OK exits 0, PIN DRIFT exits 1, and a missing fetch exits 2. Unpinned fetches still work and print the short SHA to pin next time, so write it into DA_HOMI_MEMORY.md with the install.

Provenance flags come from the hunt and ride along into the fetch manifest, with no_tags added when the remote has no tags at all. The deep option on the hunt adds release and contributor checks for the top five candidates. Read the flags, mention the ones that matter when you report what you found, and keep going, because a flag never refuses a fetch, never changes a score, and never changes an exit code. The host setup that keeps fetched code away from the owner's files, keys, and network is in assets/HOUSE.md.

```
python3 fetch.py owner/repo --receipt <receipt.json> --pin <tag or sha>
python3 fetch.py owner/repo --pin <tag or sha> --verify
python3 da_homi.py hunt "the missing capability" --deep
```

## Automatic updates (v2.2)

Installed copies do not need a fresh ZIP by hand for every release. The Hub publishes a version manifest at one stable URL, and the member token gates it and the download:

```
python3 scripts/update.py check --manifest <hub manifest url>
python3 scripts/update.py apply --manifest <hub manifest url>
```

Apply backs the install up first, never overwrites the live DA_HOMI_MEMORY.md, and never touches da-homi-cache/. A sha256 mismatch refuses with nothing changed. The operator's manifest format is in assets/update-manifest.example.json.
