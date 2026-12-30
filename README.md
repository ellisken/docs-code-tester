# docs-code-tester

An agent skill that tests code samples in Markdown documentation. It extracts every fenced code block from a docs page, checks each one against the real SDK and the package registries, and reports which samples fail and why.

It's built for docs sites that publish Markdown versions of their pages. Point it at one page, or at an `llms.txt` index to sweep an entire section.

- [`SKILL.md`](SKILL.md): instructions for a coding agent that cover setup, running, reading results, and verifying failures before reporting them.
- [`scripts/test_code_blocks.py`](scripts/test_code_blocks.py): the checker. Standard library only, Python 3.9+.
- [`findings/`](findings/): raw output from a sweep of an open-source doc set.
- [`ROADMAP.md`](ROADMAP.md): where this project is heading.

## When to use it

You can use this tool on docs you maintain or on docs someone else publishes:

- **Docs you maintain:** find the samples that broke when your SDK changed, before your readers do. Run it on
  your local Markdown files before a release, or on the pages you changed in a pull request.
- **Docs someone else maintains:** find out whether a vendor's or open source project's samples match the
  version you installed. You only need the URL of a Markdown page, not access to their repo.

The tool compares each sample with the SDK that you installed on your machine. It doesn't run the sample, so you
don't need the API keys, servers, or paid accounts that the sample would use.

### Check that it fits your docs

| Ask yourself | How to check | If the answer is no |
|---|---|---|
| Are the pages Markdown? | Local files end in `.md` or `.mdx`. For a website, add `.md` to the page URL and see whether you get plain text. | This tool can't read them. For reStructuredText, try [doccmd](https://github.com/adamtheturtle/doccmd). |
| Are most samples in Python, TypeScript, JavaScript, shell, JSON, or TOML? | Count the languages in a local folder: `grep -rhoE '^ *```[a-z]+' docs \| tr -d ' ' \| sort \| uniq -c` | The tool skips every other language. |
| Can you install the SDK that the samples import? | Run the install command from the docs, such as `pip install <package>`. | The tool can only check syntax, not whether the imports and arguments exist. |
| Does each sample include its own imports? | Look at the second or third sample on a page. If it uses a name that only an earlier sample imports, the answer is no. | The tool checks each sample alone, so it misses mistakes in those later samples. Use mktestdocs instead. The steps below this table show how. |

### If you also need to know that samples work

This tool tells you that a sample uses names and arguments that exist. It doesn't tell you that the sample
does what the page says. To check that, run the samples too:

1. Run this tool first and fix what it finds. It's quick and needs no credentials.
2. Then run the samples with a second tool, on a machine that has the credentials they need:
   - **Samples that stand alone:** `pip install pytest-markdown-docs`, then `pytest --markdown-docs docs/`.
   - **Samples that build on earlier ones:** use [mktestdocs](https://github.com/koaning/mktestdocs) and call
     `check_md_file(fpath=path, memory=True)` in a pytest test.

Both of those tools run Python samples for real, so only use them on docs you trust.

## Supported languages and checks

| Language | Checks |
|---|---|
| Python | Syntax, using the target interpreter. Every import, run in the target environment. Every attribute chain rooted at an imported name, such as `ai_coustics.EnhancerModel.QUAIL_VF_S`. Keyword arguments passed to imported callables. Optionally (`--run`), executes the block. |
| Shell (`shell`, `bash`, `console`, and `text` blocks that start with a known CLI) | `bash -n` syntax. With `--network`: `git clone` targets, and package names for pip/uv (PyPI), npm/pnpm/yarn (npm), and Homebrew, plus curl/wget URLs. Unquoted `pkg[extra]` that breaks zsh. Program output tagged as shell. |
| JSON, TOML | Parses them |
| JavaScript | `node --check`, if you have Node.js installed |
| TypeScript (`ts`, `tsx`, `jsx`) | With `--node-project`: the TypeScript compiler checks syntax, imports, members, and option names against the packages in that project. |
| Others | The script skips these |

Sample code doesn't run unless you pass `--run`. Import checks do load the packages a sample names, so use a dedicated environment. Network checks are read-only lookups.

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

For TypeScript samples, point `--node-project` at a Node.js project that has the packages:

```bash
# A Node project with TypeScript 5 and the packages the docs import
mkdir docs-node && (cd docs-node && npm init -y && npm install --ignore-scripts typescript@5 @types/node @livekit/agents zod)

python3 scripts/test_code_blocks.py https://docs.livekit.io/reference/agents/events.md \
  --python .venv-docs/bin/python --node-project docs-node
```

Example output:

```
| # | Line | Lang | Section | Status | Details |
|---|---|---|---|---|---|
| 4 | 77 | text | Install the LiveKit CLI / From Source | FAIL | fail git clone: `github.com/livekit/livekit-cli` is not a reachable repository ... |
```

The exit code is 1 when any block fails, so the script can gate a docs CI job.

## Using it as a skill

For Claude Code, clone the repo into your skills directory:

```bash
git clone https://github.com/ellisken/docs-code-tester ~/.claude/skills/docs-code-tester
```

For other agents, copy the folder into their skills directory.

Then ask something like "test the code samples on this docs page". [`SKILL.md`](SKILL.md) walks the agent through setting up the environment, running the script, triaging statuses, verifying each failure, and writing the report.

## Limits

- **It doesn't check behavior.** A sample can pass and still do the wrong thing.
- **It imports the packages that samples name.** Sample bodies run only with `--run`, but importing an
  installed package runs that package's import-time code. Use a dedicated environment.
- **It doesn't check method calls on Python objects.** It skips `session.start(...)`, because it only resolves names that the sample imports.
- **Reused names cause false failures.** If a sample imports `json` and then assigns `json = ...`, or a function
  parameter shares an imported name, the script checks later uses against the import.
- **Dynamic attributes cause false failures.** `st.session_state.messages` in Streamlit is one example.
- **Missing optional extras can look like failures.** Install the extras the docs use before you trust the results.
- **It reports moved Python modules as `env`, not `fail`.** Check `env` rows for modules inside a package you did install.
- **Shell package checks are simple.** With `--network`, the script misreads parts of
  `pip install -r requirements.txt` and `pip install x && cd y` as package names.
- **It doesn't fail the run when a page won't load.** The report says so, but the exit code is still 0.
- **TypeScript needs `--node-project`.** The script reports only syntax, imports, members, and option names.
- **Callables that take `**kwargs` skip the keyword check.**

## How it compares to other tools

Most docs-testing tools run your samples or lint them. docs-code-tester checks them against the SDK you
have installed, without running them.

| Other tool | What it does | Choose docs-code-tester when |
|---|---|---|
| [pytest-examples](https://github.com/pydantic/pytest-examples) | Lints and runs Python examples, and checks printed output | Your samples need API keys or live services to run, or your docs also have TypeScript and shell samples |
| [mktestdocs](https://github.com/koaning/mktestdocs) | Runs Markdown code blocks and docstrings under pytest | You want to check samples without running them or writing any test code |
| [pytest-markdown-docs](https://github.com/modal-labs/pytest-markdown-docs) | Runs Python samples as pytest tests | You want to check a published page from its URL, or samples you don't trust enough to run |
| [Sybil](https://github.com/simplistix/sybil) | Evaluates examples as part of your Python test run | You don't have a test suite for the docs, or someone else maintains them |
| [doccmd](https://github.com/adamtheturtle/doccmd) | Runs a command you choose, such as a linter, on code blocks | You want SDK, package name, and install command checks built in, without choosing a command for each language |
| [Twoslash](https://github.com/twoslashes/twoslash) | Adds compiler type information to TypeScript samples | You want a report on existing samples, without changing how you write or build your docs |
| [@eslint/markdown](https://github.com/eslint/markdown) | Lints Markdown and the JavaScript or TypeScript inside it | You want to know whether imports and options exist in the SDK, not whether the code follows style rules |
| [Doc Detective](https://github.com/doc-detective/doc-detective) | Runs documented procedures against your product, including its UI | You want to check code samples without writing test steps |
| [lychee](https://github.com/lycheeverse/lychee) | Finds broken links | You want to find broken code, not only broken links |

Need to confirm that samples produce the right output? See [If you also need to know that samples work](#if-you-also-need-to-know-that-samples-work).

## Contributing

[`tests/fixture.md`](tests/fixture.md) contains one block for each kind of problem the script should catch, or should *not* flag. [`tests/fixture-ts.md`](tests/fixture-ts.md) does the same for TypeScript. Run the script on both after changing a heuristic:

```bash
python3 scripts/test_code_blocks.py tests/fixture.md --python .venv-docs/bin/python --network
python3 scripts/test_code_blocks.py tests/fixture-ts.md --node-project docs-node
```

To see how many mistakes the checker catches, run the recall test. It breaks working samples on purpose and scores the checker on each kind of mistake. Run it before and after you change a check, and compare the two tables. It needs Python 3.10 or later.

```bash
python3 tests/recall.py --show-misses
```
