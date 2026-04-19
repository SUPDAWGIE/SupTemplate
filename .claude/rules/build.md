# Build & test commands

**This file is a placeholder.** Fill in your project's build and test invocations. Multiple tools (`validate-commit.sh` hook, `test` and `build` skills, `session-start.sh` banner) read this to surface the right commands to Claude.

---

## Build

```
[BUILD_COMMAND]
```

Notes:
- When to run: (e.g. "after any .ts/.py change", "before pushing", "CI only")
- Expected duration: (e.g. "~30s for incremental", "~5min for full")
- Environment requirements: (e.g. "Node 20+", "Python 3.11+", "virtualenv activated")

---

## Test

```
[TEST_COMMAND]
```

Notes:
- Test framework: (e.g. Jest, pytest, cargo test, go test)
- Coverage command: (if separate)
- Specific-test invocation: (e.g. `npm test -- path/to/file.test.ts`, `pytest tests/unit/test_foo.py::test_bar`)
- How flakes are marked: (e.g. `@pytest.mark.flaky`, `.skip.if()`, quarantine file)

---

## Lint / format

```
[LINT_COMMAND]
[FORMAT_COMMAND]
```

---

## Pre-commit hook

If you use `pre-commit`, `husky`, `lefthook`, or similar:

```
[PRE_COMMIT_INSTALL]
```

Document what it runs and why.

---

## CI

Where CI config lives: (e.g. `.github/workflows/`, `.gitlab-ci.yml`, `circleci/`)

Representative CI pipeline:
1. Install deps
2. Lint
3. Test
4. Build
5. Deploy (if main branch)

Any special CI-only flags or environment variables:
- `FOO=bar` — what it does
- `DEBUG=1` — what it does

---

## Troubleshooting

Common build failures and their fixes:

- **"Module not found"** — run `[INSTALL_COMMAND]` to refresh dependencies.
- **"Test hangs"** — check for unresolved promises / open handles. Try `--detectOpenHandles` or equivalent.
- **"Out of memory"** — increase heap: `NODE_OPTIONS="--max-old-space-size=8192"` or equivalent.

Add your own as you hit them.
