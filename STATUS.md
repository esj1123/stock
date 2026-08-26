# STATUS.md

이 문서는 현재 확인된 저장소·운영 사실만 기록한다. 다음 작업과 잔여
위험은 `AI_HANDOFF.md`, 계약과 검증 증거는 `ACCEPTANCE_TRACE.md`가 담당한다.

## Current Phase

P1/P2/P3 governed baseline maintenance, data-contract evolution, and FX
provenance review support. P4/P5 live-vault dry-run and actual-write work remain
separately approval-gated.

## Current State

The repository is a clean baseline for 06_Stock automation, prompts, templates,
and review docs. It is not the live stock vault and must not contain private
broker exports or generated personal investment records.

As of 2026-07-12, the validated implementation at `main` commit `0d7a2c6`
includes the source-index-safe holdings snapshot as-of fallback in addition to
the July Portfolio update/freshness displays and broker snapshot-date
preservation.

The as-of register applies only to holdings/balance rows that lack a
broker-provided snapshot date. It preserves broker dates, never promotes a
transaction-history date into current holdings, and labels an applied date as
user-confirmed display/review context rather than broker provenance.

The approved private register contains three user-confirmed scopes for
`2026-06-30`. Fresh dry-run validation applied the date to all 15 current
holdings rows and all 3 matching source-index rows, with zero transaction-history
applications, zero conflicts, and unchanged non-date holdings values. An
explicitly approved actual live write completed on 2026-07-11 with exit 0. The
post-write aggregate check confirmed the same 15/15 and 3/3 application counts,
zero transaction-history promotion, zero conflicts, and an unchanged raw
metadata fingerprint. The 2026-07-12 Portfolio screen check confirmed the
user-confirmed date label and broker-export disclaimer.

FX provenance tooling remains candidate/review support. Reviewed
official-FX-unavailable rows and REC-EX-01/REC-EX-12 remain review-gated; this
baseline does not authorize nearby-date substitution, forward fill, today-rate
backfill, or automatic closure.

## Current Safety Posture

- Repository baseline first.
- Live vault write never first.
- Dry-run evidence before live write.
- Private broker inputs and generated outputs stay out of Git.
- FX provenance candidates are review support only unless separately promoted by
  approved workflow changes.
- No investment recommendation, automatic thesis, automatic sell criteria, or
  trading automation is approved.

## Latest Verification

Use `VERIFICATION.md` for the command contract and `ACCEPTANCE_TRACE.md` for the
durable evidence record.

The 2026-08-26 read-only resume audit recorded:

- local `main` and `HEAD` at `bc04f9f2e7d3e0efd7527254fe2cf9eccdfe7cc2`;
- cached `origin/main` at `e8df8a46d14dbb3ca219d74741113d4cfda33668`,
  with local divergence ahead 1 and behind 0; remote freshness remains unknown
  because no fetch was performed (`remote_freshness=UNKNOWN_NO_FETCH`);
- the `changed_entries` default path detects a newly added raw entry, while the
  existing Markdown comparison explicitly preserves its `include_added=False`
  exception;
- a write-free focused in-memory check of both paths passed;
- tracked diff, staged changes, and untracked files: 0;
- full pytest, the canonical quality gate, Node preflight, provider network,
  live vault, fetch/push, Hosted workflow, release, and deployment: not run.

The 2026-08-23 behavior-change validation for local commit `bc04f9f2` recorded:

- full OS-local pytest: 350 passed;
- quality gate: all 19 checks passed;
- focused raw-addition regression and existing Markdown exception: passed;
- `git diff --check`: passed;
- no fetch, push, provider network, broker/account/order, or live-vault action.

This 2026-08-23 result is historical validation for the committed behavior. The
2026-08-26 audit confirmed preservation without rerunning the canonical suite.

The 2026-08-18 current worktree validation recorded:

- split-module pytest: 349 passed;
- quality gate: 19 checks passed;
- pre/post split pytest node IDs: 291/291 equivalent;
- original test/helper functions: 327 AST-equivalent with no mismatch;
- original schema constants: 11 AST-equivalent with no mismatch;
- QuickAdd JavaScript syntax check: passed;
- repository Python cache artifacts: 0;
- `git diff --check`: passed;
- the verification snapshot applies to the reviewed change set; use live
  `git status` and `git log` output for current commit, ahead/behind, and
  publication state rather than treating this dated snapshot as authority;
- published origin history through `682da50` is integrated into the reviewed
  change set;
- live vault, provider network, tag, release, and Git GC: not run.

The 2026-07-11 implementation and live-apply validation recorded:

- holdings snapshot as-of focused tests: 7 passed;
- full pytest: 347 passed;
- quality gate: 19 checks passed with no warning;
- `git diff --check`: passed;
- fresh live-vault dry-run: exit 0 with OS-local evidence;
- aggregate diagnostic: holdings 15/15, source index 3/3, transaction history 0,
  and conflicts 0;
- dry-run raw, live processed, and dashboard Markdown metadata: unchanged;
- explicitly approved actual live write: exit 0;
- post-write aggregate diagnostic: holdings 15/15, source index 3/3,
  transaction history 0, and conflicts 0;
- post-write raw metadata fingerprint: unchanged;
- 2026-07-12 Portfolio screen verification: user-confirmed `2026-06-30` label
  and broker-export disclaimer present;
- repo-root `.venv`: absent;
- GitHub Actions runs: none available, so local verification remains the
  operating evidence.

The dry-run reported one unrelated missing Company note warning; no note was
created. The private register, OS-local evidence, and approved live output now
reflect the user-confirmed date. No provider network access or REC closure was
performed; REC-EX-01 and REC-EX-12 remain review-gated.
