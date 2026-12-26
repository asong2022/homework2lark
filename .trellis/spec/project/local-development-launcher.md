# Local Development Launcher

## 1. Scope / Trigger

Use this contract when changing the Windows double-click launcher, local dependency preparation, port 8000, or the command that starts the FastAPI evidence service. The product has no Web frontend; the launcher prepares and starts only the API required by Agent/Skill intake.

## 2. Signatures

```powershell
powershell -ExecutionPolicy Bypass -File scripts/start-local.ps1 `
  -Mode <bootstrap|api|prepare> `
  [-TimeoutSeconds 10..600]
```

Shared runtime entry:

```text
runtime_service.py prepare --repo-root <repo> [--timeout-seconds 1..600]
runtime_service.py prepare-db --repo-root <repo>
runtime_service.py check --repo-root <repo>
```

## 3. Contracts

- `bootstrap` is the teacher-facing path: preserve/create `.env`, incrementally sync runtime dependencies and delegate to `runtime_service.py prepare`. The shared helper checks migration head and repository/database identity, starts a hidden service if absent, and reuses an already matching healthy service. `TimeoutSeconds` is forwarded as the real startup deadline.
- `prepare` syncs dependencies and delegates to `prepare-db`, reusing the same port/migration protections without spawning an API. A matching already running service may remain running.
- `api` is an explicit developer foreground/`--reload` mode, not a second teacher bootstrap implementation. Do not launch a new PowerShell window for teacher bootstrap.
- The Windows wrapper uses fixed port 8000. It never kills another listener or silently chooses a port; the shared helper may accept an explicit test port.
- Existing `.env`, SQLite data, storage, uploads and credentials are preserved. A missing `.env` is copied from `.env.example`, whose OCR default is hosted `PaddleOCR-VL-1.6`.
- Dependency preparation uses `uv sync --locked --no-dev --extra documents --inexact`. uv owns incremental synchronization; do not add a second lock-marker cache that can miss an extra. Existing optional OCR packages are preserved and developer tools are not required for teacher startup.
- The PowerShell script retains UTF-8 BOM for Windows PowerShell 5.1, whose default decoding otherwise corrupts Chinese strings and may fail parsing. Python JSON runs with UTF-8.

## 4. Validation & Error Matrix

| Condition | Result | Existing data |
|---|---|---|
| `uv` missing | clear install hint | unchanged |
| matching healthy service on port 8000 | reuse after shared head/identity check | unchanged |
| matched repository/database, changed or missing configuration marker | `runtime_configuration_changed` requiring `restart_runtime` | no duplicate spawn or automatic termination |
| unknown or stale occupied port | stop before migration/spawn; no process killed | unchanged |
| dependency sync fails | non-zero exit with visible reason | `.env`/data retained |
| migration fails | non-zero exit; API not started | database file retained for diagnosis |
| API exits or health times out | shared runtime reports failure and stops only its own new process | data/storage retained |

## 5. Good / Base / Bad Cases

- Good: first bootstrap prepares a matching hidden API; a second bootstrap reuses it without a duplicate process.
- Base: `prepare` reaches migration head but leaves the port free; the Agent later starts the same runtime.
- Bad: require Node/npm, start a browser, recreate `.env`, delete data, start a removed Web service, or silently use a different port.

## 6. Tests Required

- Parse the script with PowerShell and confirm only `bootstrap|api|prepare` are accepted.
- Run `prepare` in a disposable checkout with spaces/Chinese path and verify migration head, unchanged `.env`, and no new listener.
- Run shared runtime startup in an isolated database and assert matching health, real image/revision HTTP behavior, and repeated-prepare process reuse.
- Test occupied-port protection for both full and database-only preparation. Parse with Windows PowerShell rather than assuming UTF-8-aware pwsh is equivalent.
- Run backend quality gates after launcher/config changes.

## 7. Wrong vs Correct

Wrong:

```text
install npm workspace -> start API + removed Web -> open browser
```

Correct:

```text
preserve config/data -> uv sync runtime -> shared prepare/identity/health -> reuse or hidden API
```
