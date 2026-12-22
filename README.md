# CaseCrush

**Turn a failing random test into a tiny, reproducible counterexample.**

CaseCrush is a local differential-testing toolkit for competitive programmers. Compare a candidate solution with a trusted reference, then automatically reduce failing inputs and inspect a portable HTML report. No runtime dependencies, API keys, or cloud services.

[中文说明](README.zh-CN.md) · [Example HTML report](demo/report.html) · [MIT License](LICENSE)

![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue) ![License: MIT](https://img.shields.io/badge/license-MIT-green)

## A real example

A buggy Kadane implementation returns `0` for an all-negative array. With seed 42, CaseCrush reduced a 24-element random input to:

```text
1
-1
```

| Reference | Candidate | Result |
| --- | --- | --- |
| -1 | 0 | Wrong answer |

Six shrink attempts. The input went from 94 bytes to 5 bytes (see the actual report for measured byte counts). Every accepted shrink preserves the same failure category and passes the optional validator.

## Quick start

Requires Python 3.10+. The bundled C++ example also requires `g++` on PATH (MinGW-w64 or MSYS2 on Windows).

From the repository root:

```bash
python examples/max-subarray/build.py
python -m casecrush examples/max-subarray/config.json --case-seed 42 --out report
```

Exit code `1` is expected: the example intentionally contains a bug. Open `report/report.html` in a browser. The report is standalone and does not send any data online.

To test 500 randomized inputs:

```bash
python -m casecrush examples/max-subarray/config.json --cases 500 --seed 2026 --out report
```

To rerun a saved failure:

```bash
python -m casecrush examples/max-subarray/config.json --replay report/counterexample.in --out replay-report
```

Optional local installation: `python -m pip install .`, then use `casecrush` instead of `python -m casecrush`. The package is not yet published on PyPI.

## Your own problem

Create a JSON configuration next to your programs. Commands are argument arrays, not shell strings. They run relative to the config's directory. `{python}` resolves to the current interpreter; `{seed}` is replaced in generator arguments with the case seed.

```json
{
  "generator": ["{python}", "gen.py", "{seed}"],
  "reference": ["./brute.exe"],
  "candidate": ["./fast.exe"],
  "validator": ["{python}", "validate.py"],
  "timeout": 2,
  "compare": "tokens",
  "shrink": "counted_ints",
  "budget": 120
}
```

The generator should print a deterministic test case to stdout given its seed. The reference and candidate read stdin and write answers to stdout. The optional validator exits zero only for valid inputs. A failing reference, invalid generated case, or failed candidate launch is treated as a setup error rather than a discovered algorithm bug.

| Setting | Behavior |
| --- | --- |
| `compare: tokens` | Ignore whitespace differences; compare token sequences |
| `compare: exact` | Compare decoded output text exactly |
| `shrink: none` | Preserve original input (default) |
| `shrink: lines` | Greedily delete whole lines; validator strongly recommended |
| `shrink: counted_ints` | For inputs `n` followed by exactly `n` integers: delete chunks, repair n, and simplify integers |
| `timeout` | Per-command wall-clock timeout in seconds |
| `budget` | Maximum number of tested shrink candidates |

Output files: `original.in`, `counterexample.in`, `expected.out`, `actual.out`, `report.json`, `report.html`. The report includes the seed, status, inputs, outputs, stderr, timings in JSON, and shrink attempts. Exit codes: `0` all passed, `1` failure found, `2` configuration/reference error. The first failure stops a run.

## Design and limitations

1. Generate a deterministic case from an individual seed.
2. Validate it, if configured.
3. Compare the reference and candidate; distinguish mismatches, runtime errors, and timeouts.
4. Retry a failure before shrinking; preserve the failure category, not necessarily its root cause.
5. Greedily delete chunks and simplify integers within the budget. This is not a proof of global minimality.
6. Save the case and a self-contained report.

A correct reference is essential. Use a validator for structured inputs. Timeouts and nondeterministic programs can be flaky. The tool executes **trusted local commands only**: it is not a sandbox, does not cap memory or output size, and does not guarantee termination of spawned descendants. Do not run untrusted downloaded code with it. The output directory's report files are overwritten on the next failing run.

## Development

```bash
python -m unittest discover -s tests -v
```

CI is configured for Python 3.10 and 3.13 on Windows, Linux and macOS. The initial release was tested locally on Linux with Python 3.13 and g++; hosted CI still needs to run after publishing.

## Roadmap

- Graph/tree-aware shrinking and custom reducers
- Floating-point comparison and custom checkers
- Parallel test workers and richer reproducibility metadata
- Optional compiler integration and a terminal dashboard

Issues, bug reports and small reproducible input examples are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

MIT.
