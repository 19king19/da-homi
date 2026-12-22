![Da Homi v2.3 by 19Keys](docs/da-homi.png)

**Da Homi helps your AI agent find and test tools on GitHub.** If nothing fits, your agent can build a small solution and test it against a result you choose.

**[Download Da Homi v2.3 for free](https://github.com/19king19/da-homi/releases/download/v2.3/da-homi-v2.3.zip)** · [Read the one-page PDF](docs/quick-start.pdf) · [Download the interactive guide](https://github.com/19king19/da-homi/releases/download/v2.3/da-homi-quick-start.html)

## Get started

You’ll need a computer with **Codex** or **Claude Code**, [Python 3](https://www.python.org/downloads/) and [Git](https://git-scm.com/downloads). Your agent needs permission to run local commands. Searching GitHub requires an internet connection.

### 1. Unzip the download

Open [da-homi-v2.3.zip](https://github.com/19king19/da-homi/releases/download/v2.3/da-homi-v2.3.zip). Inside is a folder named `da-homi`. Check that it contains `SKILL.md`, `VERSION` and `scripts`.

### 2. Copy the folder into your agent

Pick the row for your app. Copy the whole `da-homi` folder into the middle column. Create any missing folders first.

| App | Copy into | Start a new chat and type |
| --- | --- | --- |
| [Codex](https://learn.chatgpt.com/docs/build-skills) | `~/.agents/skills/` | `$da-homi` |
| [Claude Code](https://code.claude.com/docs/en/skills) | `~/.claude/skills/` | `/da-homi` |

The `~` means your home folder. On Mac, press **Shift + Command + G** in Finder to enter a path. On Windows, open `%USERPROFILE%` in File Explorer. If your agent runs in WSL, use its Linux home folder.

### 3. Try your first search

Add this request after the skill name. Use the copy button on the right.

```text
Search GitHub for a tool to turn a CSV file into a bar chart.
Compare two options and show the links and search record.
Stop before downloading or running either tool.
```

**What to look for** — Open the links and check that each tool can make a bar chart from a CSV. Da Homi saves its search record under `da-homi-cache/runs/` inside the skill folder.

### 4. Check the result on a sample

Once you’ve reviewed a tool and are ready to try it, give your agent a result you can check.

```text
Use sample sales data only. Monday had 3 sales and Tuesday had 7.
Show me what you plan to run and wait for my approval.
Then make a bar chart and check both labels and values.
```

Keep passwords, customer data and private file names out of searches. Da Homi checks for warning signs, but its test runner does not isolate unfamiliar code by default.

## Need help?

<details>
<summary><strong>Da Homi doesn’t appear in my agent</strong></summary>

Look for the file that matches your setup.

- Codex uses `~/.agents/skills/da-homi/SKILL.md`.
- Claude Code uses `~/.claude/skills/da-homi/SKILL.md`.

If you see `da-homi/da-homi/`, move the inner folder up one level. Reopen the agent and try the skill name again. Version 2.3 runs inside your agent. The included avatar is a demo.

</details>

<details>
<summary><strong>The search failed or returned no matches</strong></summary>

From the installed `da-homi` folder, run this in a terminal to check the search directly.

```sh
python3 scripts/da_homi.py hunt "CSV to chart"
```

- `CONTINUE` means GitHub returned candidates. Review them before running anything.
- `no_candidates` means the search ran but found no matches. Try a more specific phrase.
- `search_failed` means the search did not complete. Check your connection and GitHub access. If you hit a rate limit, wait or sign in with the optional [GitHub CLI](https://cli.github.com/).

</details>

<details>
<summary><strong>Which file should I download?</strong></summary>

Use **da-homi-v2.3.zip** on the [release page](https://github.com/19king19/da-homi/releases/tag/v2.3). GitHub also generates source archives with different folder names. Open the downloaded HTML guide in a browser for copyable prompts and troubleshooting.

If you already use Da Homi, back up your existing folder before replacing it. Keep your personal `DA_HOMI_MEMORY.md` and `da-homi-cache/` private.

</details>

[Report a problem](https://github.com/19king19/da-homi/issues/new) · [Technical reference](docs/reference.md) · [What changed](CHANGELOG.md)
