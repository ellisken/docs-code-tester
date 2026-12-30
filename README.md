# docs-code-tester

An agent skill that tests code samples in Markdown documentation. It extracts every fenced code block from a docs page, checks each one against the real SDK and the package registries, and reports which samples fail and why.

It's built for docs sites that publish Markdown versions of their pages. Point it at one page, or at an `llms.txt` index to sweep an entire section.

- [`SKILL.md`](SKILL.md): instructions for a coding agent that cover setup, running, reading results, and verifying failures before reporting them.
- [`scripts/test_code_blocks.py`](scripts/test_code_blocks.py): the checker. Standard library only, Python 3.9+.
- [`findings/`](findings/): raw output from a sweep of an open-source doc set.

## Supported languages and checks

| Language | Checks |
|---|---|
| Python | Syntax, using the target interpreter. Every import, run in the target environment. Every attribute chain rooted at an imported name, such as `ai_coustics.EnhancerModel.QUAIL_VF_S`. Keyword arguments passed to imported callables. Optionally (`--run`), executes the block. |
| Shell (`shell`, `bash`, `console`, and `text` blocks that start with a known CLI) | `bash -n` syntax. With `--network`: `git clone` targets, and package names for pip/uv (PyPI), npm/pnpm/yarn (npm), and Homebrew, plus curl/wget URLs. Unquoted `pkg[extra]` that breaks zsh. Program output tagged as shell. |
| JSON, TOML | Parses them |
| JavaScript | `node --check`, if node is installed |
| TypeScript, others | Reported as skipped |

Nothing executes unless you pass `--run`. Network checks are read-only lookups.

## Quick start

```bash
# An environment with the SDK the docs describe
uv venv .venv-docs --python 3.12
uv pip install --python .venv-docs/bin/python 'livekit-agents[mcp]' livekit-plugins-ai-coustics

# One page
python3 scripts/test_code_blocks.py https://docs.livekit.io/agents/start/voice-ai.md \
  --python .venv-docs/bin/python --network

# A whole section, problems only
python3 scripts/test_code_blocks.py https://docs.livekit.io/agents/llms.txt --index \
  --python .venv-docs/bin/python --network --only-problems > report.md
```

Example output:

```
| # | Line | Lang | Section | Status | Details |
|---|---|---|---|---|---|
| 4 | 77 | text | Install the LiveKit CLI / From Source | FAIL | fail git clone: `github.com/livekit/livekit-cli` is not a reachable repository ... |
```

The exit code is 1 when any block fails, so the script can gate a docs CI job.

## Using it as a skill

Copy this folder into your agent's skills directory, for example `~/.claude/skills/docs-code-tester/` for Claude Code. Then ask something like "test the code samples on this docs page". [`SKILL.md`](SKILL.md) walks the agent through setting up the environment, running the script, triaging statuses, verifying each failure, and writing the report.

[`tests/fixture.md`](tests/fixture.md) contains one block for each kind of problem the script should catch, or should *not* flag. Run the script on it after changing a heuristic:

```bash
python3 scripts/test_code_blocks.py tests/fixture.md --python .venv-docs/bin/python --network
```

## Limits

- Calls on instances (`session.start(...)`) can't be resolved statically. Only checks names imported in the block.
- Skips keyword checks for callables that take `**kwargs`.
