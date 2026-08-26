# AI_HANDOFF.md

## Purpose

Give future Codex sessions the next work, operating constraints, and residual
risks for 06_Stock baseline automation. Current facts belong in `STATUS.md`;
durable contracts and evidence belong in `ACCEPTANCE_TRACE.md`.

## Read First

Follow the read order in `AGENTS.md`. The important sequence is:

1. Scope and safety rules.
2. Product and MVP contracts.
3. Current status.
4. Project boundary and data scope.
5. Phase and approval rules.
6. Verification expectations.
7. Acceptance trace.

## Current Approved Work Type

P1/P2/P3 repository baseline, data-contract, and report-only provenance-review
work when explicitly requested and scoped. P4/P5 live-vault work, provider
network access, push/release work, and other external side effects still require
separate approval.

## Current Baseline

- The 2026-08-26 read-only resume audit confirmed local `main` and `HEAD` at
  `bc04f9f2e7d3e0efd7527254fe2cf9eccdfe7cc2`. Cached `origin/main` remains
  `e8df8a46d14dbb3ca219d74741113d4cfda33668`; the local branch is ahead 1 and
  behind 0, but remote freshness is unknown because no fetch was performed
  (`remote_freshness=UNKNOWN_NO_FETCH`).
- Commit `bc04f9f2` makes raw immutability fail closed when a raw entry is added
  and retains the existing Markdown exception through explicit
  `include_added=False`. Its focused regression remains present.
- The 2026-08-23 behavior-change validation recorded 350 passing pytest tests
  and all 19 quality-gate checks. The 2026-08-26 audit reran only a write-free
  focused in-memory check, which passed; full pytest, the quality gate, and Node
  preflight were not rerun.
- The reviewed change set covers repository routing, QuickAdd schema v2,
  quality-gate cache hygiene, and test-module splitting. Use live `git status`
  and `git log` output for current commit, ahead/behind, and publication state;
  this handoff does not freeze those transient Git facts.
- Published origin history through `682da50` is integrated. Published commits
  `a53b8ec` and `560cfe1` replace tree-equivalent local duplicates; the nine
  unique structure and verification commits were replayed above that history.
- The 2026-08-18 worktree verification passed 349 pytest tests and all 19
  quality-gate checks; pre/post split node IDs and original test/helper ASTs are
  equivalent, and repository Python cache artifacts are absent.
- The prior source-index fallback patch remains committed at `main` commit
  `0d7a2c6`; its historical live-write evidence does not authorize a future
  live write.
- 2026-07-11 validation: 7 focused holdings snapshot as-of tests passed, full
  pytest passed with 347 tests, and all 19 quality-gate checks passed.
- The private `holdings_snapshot_asof.csv` register fills only missing
  holdings/balance snapshot dates. Broker dates win, transaction-history dates
  are never promoted, and applied dates are labeled as user-confirmed
  display/review context.
- The approved private register contains three scopes for `2026-06-30`. Fresh
  dry-run evidence confirms holdings 15/15 and marketless source index 3/3, with
  zero unexpected applications and zero conflicts.
- An explicitly approved actual live write completed on 2026-07-11 with exit 0.
  Post-write checks confirmed holdings 15/15, marketless source index 3/3, zero
  transaction-history promotion, zero conflicts, and an unchanged raw metadata
  fingerprint. The 2026-07-12 Portfolio screen check confirmed the
  user-confirmed date label and broker-export disclaimer.
- FX candidates and reviewed official-FX-unavailable context do not close
  REC-EX-01 or REC-EX-12 and do not authorize date substitution.

## Work Allowed By Default

- Read repository docs and code.
- Make scoped changes to approved repository files when requested.
- Add or update synthetic tests for behavior changes.
- Run repo-local verification commands when they are in scope.
- Report private-data risks by sanitized summary.

## Work Not Allowed By Default

- Editing the live stock vault.
- Copying live vault files or private broker files into this repository.
- Reading or modifying ignored raw/processed/export/log folders unless the task
  explicitly requires a local verification path and the output stays untracked.
- Storing secrets, credentials, account identifiers, tokens, certificates, or
  order passwords.
- Creating trading, order-placement, broker-account mutation, or recommendation
  behavior.
- Running provider network calls unless opt-in approval is explicit.
- Pushing, tagging, releasing, publishing, deploying, creating CI workflows, or
  uploading artifacts.

## Existing FX Provenance Work To Respect

The repository includes FX provenance review-support work in:

- `05_Principles/FX_Conversion_Rules.md`
- `.agents/skills/`
- `40_Knowledge/FX_Provenance_Runbook.md`
- `70_Imports/scripts/fx_provenance_*.py`
- `70_Imports/scripts/tests/test_fx_provenance_*.py`

Do not revert, overwrite, or promote that work beyond report-only review support
unless the owner explicitly asks.

## No-Touch Summary

- Live stock vault.
- `70_Imports/raw/`.
- `70_Imports/processed/`.
- `70_Imports/exports/`.
- `70_Imports/logs/`.
- Private note folders such as `20_Companies/`, `30_Trades/`, `31_Cashflows/`,
  `50_Journal/`, `60_Library/`, and `90_Attachments/`.
- Local environment and cache folders.

## Verification Handoff

- Use `VERIFICATION.md` for the command set.
- Run focused tests for behavior changes.
- Run the canonical full pytest and quality-gate sequence in `VERIFICATION.md`
  before closing behavior changes unless explicitly out of scope.
- Mark skipped checks as `NOT RUN` with reasons.
- For live writes, require dry-run evidence and explicit live-write intent.
- The raw-addition safety contract is recorded as `STK-AT-68`. Its 2026-08-23
  canonical result was 350 passing tests and all 19 quality-gate checks. The
  later 2026-08-26 read-only audit confirmed the committed focused behavior but
  did not rerun pytest, the quality gate, or Node preflight.
- The 2026-08-18 canonical validation passed 349 tests and all 19 quality-gate
  checks with the required Node preflight and zero repository Python caches.
  No GitHub Actions run is available, so this local result remains historical
  repository verification evidence for that reviewed change set.
- The private register exists, fresh OS-local dry-run evidence confirmed the
  expected holdings/source-index application, and the separately approved
  actual live write completed with matching post-write aggregates.
- Repeat the dry-run if code, register, or raw input changes. Any future actual
  live write still requires matching evidence review and separate explicit
  approval.

## Next Work And Residual Risk

- The published baseline and the nine unique structure/verification commits are
  reconciled. Acceptance IDs preserve published `STK-AT-64` and use
  `STK-AT-65` through `STK-AT-68` for the new contracts.
- Local commit `bc04f9f2` is not present in the cached `origin/main` ref. Remote
  freshness and adoption remain unknown until separately approved remote
  inspection or publication work occurs; this handoff does not authorize it.
- Use live `git status` and `git log` for the current HEAD and ahead/behind
  state. Push, tag, release, PR, and publication remain separate owner
  decisions; live refs are the authority for whether an approved action was
  performed.
- Rerun the canonical verification sequence after any later behavior or test
  change; do not reuse this dated result for a changed tree.
- The quality gate executes against the baseline repository and may refresh
  ignored, private-free processed verification artifacts. Do not add or commit
  those generated files.
- Any future live-vault dry-run requires new read-only approval and fresh
  evidence. The 2026-07 evidence must not be reused as future authorization.

## Closeout Format

Every closeout should include:

- outcome;
- files changed;
- commands run;
- commands intentionally not run;
- safety checks;
- live-vault dry-run and actual-write status;
- unresolved risks or assumptions;
- next recommended step.
