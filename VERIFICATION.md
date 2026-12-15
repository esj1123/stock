# VERIFICATION.md

## Purpose

Define verification expectations for 06_Stock baseline automation.

## Standard Local Verification

For behavior changes, use the OS-local virtual environment and temp roots. This
is the canonical local verification command sequence; other documents should
link here instead of defining a different pytest invocation.

```powershell
$ErrorActionPreference = "Stop"
$RepoRoot = (git rev-parse --show-toplevel).Trim()
if ($LASTEXITCODE -ne 0 -or [string]::IsNullOrWhiteSpace($RepoRoot)) {
    throw "could not resolve the Git worktree root"
}
$VenvPython = Join-Path $env:LOCALAPPDATA "06_Stock\.venv\Scripts\python.exe"
$env:STOCK_PYTEST_TMPDIR = 'D:\Codex\_tmp'
$PytestBaseTmp = Join-Path $env:STOCK_PYTEST_TMPDIR ("stock-native-" + [guid]::NewGuid().ToString("N"))
$NodeCommand = Get-Command node -CommandType Application -ErrorAction SilentlyContinue

if (-not (Test-Path -LiteralPath $VenvPython -PathType Leaf)) {
    throw "OS-local venv Python not found: $VenvPython"
}
if ($null -eq $NodeCommand) {
    throw "Node.js is required for the QuickAdd contract verification"
}
if (-not [string]::IsNullOrWhiteSpace($env:PYTEST_ADDOPTS)) {
    throw "Full verification requires a shell without PYTEST_ADDOPTS."
}

& $NodeCommand.Source --check (Join-Path $RepoRoot "00_Config\QuickAdd\Stock_Command_Center.js")
if ($LASTEXITCODE -ne 0) { throw "QuickAdd JavaScript syntax check failed with exit $LASTEXITCODE" }

Set-Location (Join-Path $RepoRoot "70_Imports\scripts")
& $VenvPython -B -m pytest tests -p no:cacheprovider --basetemp $PytestBaseTmp
if ($LASTEXITCODE -ne 0) { throw "pytest failed with exit $LASTEXITCODE" }

Set-Location $RepoRoot
& $VenvPython -B scripts\quality_gate.py
if ($LASTEXITCODE -ne 0) { throw "quality gate failed with exit $LASTEXITCODE" }

$RepoCaches = @(
    Get-ChildItem -LiteralPath $RepoRoot -Recurse -Force -ErrorAction Stop |
        Where-Object {
            $_.Name -eq "__pycache__" -or
            $_.Name -eq ".pytest_cache" -or
            (-not $_.PSIsContainer -and $_.Extension -eq ".pyc")
        }
)
if ($RepoCaches.Count -ne 0) {
    throw "repository Python cache artifacts found: $($RepoCaches.Count)"
}

git diff --check
if ($LASTEXITCODE -ne 0) { throw "git diff --check failed with exit $LASTEXITCODE" }
git status --short --branch
if ($LASTEXITCODE -ne 0) { throw "git status failed with exit $LASTEXITCODE" }
```

Use a fresh native path for every invocation, including focused reruns. The
Windows parent must already exist under `D:\Codex\_tmp` and must not use links.
Do not pre-create `--basetemp`. Stock's test fixtures create separate case
and native directories; the quality gate lets them choose a fresh native path.

After successful teardown and a successful session result, Windows pytest
releases only its own `stock-cases-*` and native trees. The gate uses the same
rule for its synthetic `stock-gate-*` workspace. To keep successful evidence,
append `--keep-stock-temp` to pytest or to the gate (also forwarded to its
pytest child). A failed, interrupted, skipped or otherwise unconfirmed run is
not eligible. Hard termination can prevent the exit report.

The test harness records identities at creation, not by adopting the contents
of a directory at exit. This includes synthetic SQLite files only when their
creation is tracked. It checks the entire tree without following links and
holds Windows handles through identity revalidation and disposal. Replacement,
reparse points, multiple file links, unknown entries, external copies and
inaccessible items stop cleanup. The synthetic cache modules also require their
original bytes and metadata. Only empty directories can be released without
Windows handle support. New native writers that bypass the tracked Python
creation operations must supply creation evidence or their output stays
unregistered. Use synthetic inputs only; never put personal data, real
databases or backups in a test workspace.

The harness observes Python file and SQLite inputs during fixture setup, the
test and teardown for Stock and native temp fixtures. It recognizes the
baseline principal-rules reference and temporary workbook XML created by the
writer, without claiming either for deletion. It is not a sandbox for arbitrary
native I/O, preloaded data or external processes. Do not import such data into
the test trees. The gate requires the pytest completion signal as well as a
zero exit code; a partial collection is not a full verification.

Report `Stock pytest retained:` and `Stock quality gate retained:` paths.
Verify the absence of `released:` roots; do not remove retained paths, old
runs or shared parent directories. This is not permission to sweep temp data.

The quality gate accepts only its own repository as `--vault-root`. Run the
full checks without `PYTEST_ADDOPTS` so inherited options cannot select just
part of the suite or collect tests without running them.

The quality gate runs the repository code and pytest, but uses a fresh
`stock-gate-*` directory under the test parent for pipeline data. It creates a
synthetic holdings workbook and a dashboard with a user section there. It does
not use the repository's raw inputs, processed data or dashboards as fixtures.
The gate checks raw immutability, Markdown outside-block preservation, processed
output contracts and sensitive-pattern candidates in generated blocks there.
The pipeline child returns its creation identities to the gate. Missing proof
prevents workspace cleanup even if the pipeline returns zero.

Node.js is a required verification dependency because pytest executes the
QuickAdd JavaScript report contract. Missing Node.js is a verification failure,
not a skipped or passing QuickAdd check.

## Docs-Only Verification

For a scoped docs-only contract change, the minimum acceptable verification is:

```powershell
$ErrorActionPreference = "Stop"
git status --short --branch
if ($LASTEXITCODE -ne 0) { throw "git status failed with exit $LASTEXITCODE" }
git diff --check
if ($LASTEXITCODE -ne 0) { throw "git diff --check failed with exit $LASTEXITCODE" }
```

Then review changed files against:

- `PROJECT_BOUNDARY.md`
- `DATA_SCOPE.md`
- `SAFETY_POLICY.md`
- `APPROVALS.md`

If tests or the quality gate are not run for docs-only work, report them as
`NOT RUN` with a reason. Do not imply they passed.

## Live-Vault Dry-Run Verification

Before any actual live-vault write:

1. Verify the baseline repository first.
2. Run the import entrypoint with `--dry-run`.
3. Write dry-run evidence outside this repository, outside the live vault, and
   outside Google Drive synced folders.
4. Review expected file changes.
5. Confirm no private raw values are copied into closeout.

Dry-run evidence is a precondition for actual live writes. It is not itself
approval for the write.

## Actual Live Write Verification

Actual live writes require matching evidence and all live-write confirmation
flags enforced by `70_Imports/scripts/main.py`.

Closeout must report:

- baseline verification result;
- dry-run evidence path class, not private contents;
- expected changes reviewed;
- actual live-write command status;
- changed live-vault path summary;
- safety checks;
- risks and assumptions.

## NOT RUN Principle

If a check was not executed, mark it `NOT RUN` and explain why. Do not mark
unrun checks as passing.

## Safety Pattern Interpretation

Policy wording such as `password`, `token`, `account`, `broker`, or `API key`
inside safety rules is not automatically a secret leak. A private value or
assignment is the stop condition. Report possible private values without
printing them.
