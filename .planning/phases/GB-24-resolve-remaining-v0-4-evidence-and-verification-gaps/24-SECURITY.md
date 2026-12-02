---
phase: "24"
slug: "resolve-remaining-v0-4-evidence-and-verification-gaps"
status: verified
threats_open: 0
asvs_level: 1
created: "2026-11-16"
---

# Phase 24 — Security

> ASVS L1 review of the bounded evidence assessment and its production checker controls.

---

## Trust Boundaries

| Boundary | Description | Data Crossing |
|----------|-------------|---------------|
| Report fields → accepted evidence | Locally authored assessment claims are checked against immutable source facts and preserve unresolved authority gates. | Report rows, requirement owners/statuses, source paths and blob digests |
| Revision argument → immutable source | Full commit identities select Git objects rather than mutable refs or dirty checkout contents. | Input, baseline, checker/report, and handoff commit identities |
| Historical outcome → current disposition | Historical passes and metadata do not promote current freshness, rights, or requirement completion. | Prior verification outcomes, current audit disposition, freshness and remaining gates |
| Roadmap exception → execution budget | D-205 permits only the exact sixth phase and one ordinary plan under the actual 40-plan ceiling. | Phase names, declared caps, plan paths, and approval record |

---

## Threat Register

| Threat ID | Category | Component | Severity | Disposition | Mitigation | Status |
|-----------|----------|-----------|----------|-------------|------------|--------|
| T-24-01 | Tampering | v04-gap-assessment report parser | high | mitigate | Exact row/key/source checks plus causal production-CLI controls for false completion, owner drift, and freshness promotion; the complete 632-control self-test passed at `65b31a69840bfec232806f808f03fb44c6e21174`. | closed |
| T-24-02 | Tampering / Repudiation | Git snapshot and evidence boundary | high | mitigate | Full immutable input and baseline commits, source digests, historical-byte comparison, and substitution/dirty-tree controls; immutable controls pass at `65b31a69840bfec232806f808f03fb44c6e21174`. | closed |
| T-24-03 | Elevation of privilege | Evidence and pending-verification handoff | high | mitigate | Production handoff validation preserves Pending owners, `open`/`gaps_found`, the independent D-103 gate, and phase-verification routing; immutable controls pass at `65b31a69840bfec232806f808f03fb44c6e21174`. | closed |
| T-24-04 | Tampering | D-205 plan-cap exception | high | mitigate | Candidate `65b31a69840bfec232806f808f03fb44c6e21174` strips exactly one leading BOM before the canonical fence match and fails closed on repeated BOMs. Immutable production-CLI controls pass with 632 controls; the exact-candidate deep review is clean; only the two configured CTests passed with TIMEOUT=30 and the 125-control floor. See `24-RECOVERY-REVIEW.md` and `24-VALIDATION.md`. | closed |
| T-24-05 | Denial of service | planning_hygiene_controls | medium | mitigate | Reused bounded fixtures and the existing 30-second timeout; only `plan_cap` and `planning_hygiene_controls` ran at candidate `65b31a69840bfec232806f808f03fb44c6e21174`, preserving the 125-control floor. | closed |
| T-24-SC | Tampering | Package installs | high | mitigate | No dependency or package-manager installation was introduced; the checker uses the existing Python standard library and CMake tooling. | closed |

*Status: verified — all six threats are mitigated; no accepted risk or requirement status changed*
*Severity: critical > high > medium > low — only open threats at or above workflow.security_block_on count toward threats_open*
*Disposition: mitigate (implementation required) · accept (documented risk) · transfer (third-party)*

---

## Accepted Risks Log

No accepted risks.

---

## Security Audit Trail

| Audit Date | Threats Total | Closed | Open | Run By |
|------------|---------------|--------|------|--------|
| 2026-11-16 | 6 | 5 | 1 | Orchestrator; T-24-04 reopened by exact-candidate code review |
| 2026-11-17 | 6 | 6 | 0 | Orchestrator; exact-candidate recovery review and focused checks |

---

## Sign-Off

- [x] All threats have a disposition (mitigate / accept / transfer)
- [x] Accepted risks documented in Accepted Risks Log
- [x] `threats_open: 0` confirmed
- [x] `status: verified` set in frontmatter

**Approval:** recovery mitigation verified for Phase 24 assessment scope; original requirements and milestone gates remain open

## D-285 Active Administrative Scope Security Review — 2026-12-02

This addendum applies to the D-283/D-284/D-285 documentation-only closeout. The older threat register and source assessment above remain historical evidence; this table records the current administrative controls. No emulator code, candidate, fixture, ROM, build, or runtime is in scope.

| Threat ID | Category | Component | Severity | Disposition | Current mitigation and evidence | Status |
|-----------|----------|-----------|----------|-------------|---------------------------------|--------|
| T-24-116 | Tampering | D-209 dispositions and protected archive | high | mitigate | The D283 contract compares all requirement rows and pinned archive blobs; causal controls reject false completion, omitted gaps, budget renewal, and replay. D-285 continues to require exact archive/requirement identities. | closed |
| T-24-117 | Repudiation | Phase 24.1 saved one-shot outcome | high | mitigate | The closeout records the saved transcript hashes and separate terminal/verified states. No source or one-shot operation is replayed; the current 24.1 formal report passes 17/17 from saved evidence. | closed |
| T-24-118 | Elevation of privilege | Native phase completion and archive commands | high | mitigate | D-285 allows only one `phase.complete 24` transition after a fresh current-runtime projection; D-290 permits the same checked two-file ROADMAP/STATE normalization to the authoritative ledger, phase plan accounting, and current handoff/session prose after native output. D-291 records matching projection and real outputs, timestamp-window checks, no requirement update, no auto-prune, and no archive change. State.json remains native-generated except `updated_at`; no milestone archive is permitted. | closed; D-291 accepted |
| T-24-119 | Tampering | Protected-main documentation handoff | high | mitigate | Exact path allowlist, live main/protection readback, same-head review, current required statuses, server enforcement, and clean-main evidence are mandatory. If any gate fails, stop without merge; no bypass is authorized. | closed by fail-closed process; PR pending |
| T-24-120 | Information disclosure | Saved transcript and public closeout | medium | mitigate | Only sanitized hashes and necessary result fields are published; local transcript paths, UUIDs, personal data, helper/patch files, and source-package bytes stay local. | closed |
| T-24-SC | Tampering | Package installs | high | accept | No dependency or package-manager installation is in scope; if required, stop. | closed |

D-286 corrected the PR-base inventory: live `main` at `73bdc6f0869fe90ff61091d00567c325ebc58717` tracks `.planning/state.json` (blob `2695d2f249a5d0aa2bfa5b8f1818a76599552d66`). Include only the exact D-285 projected and real transition output in the planning-only PR; the pre-transition recovery copy is not eligible. D-209 archive and requirement bytes remain unchanged. `threats_open` remains 0; the protected-main PR is still pending and must pass its independent review/check/protection gates.

## Security Audit 2026-12-02

| Metric | Count |
|---|---|
| Threats found | 6 |
| Closed | 6 |
| Open | 0 |


## D-290 State Reconciliation Control — 2026-12-02

The native projection exposed a mismatch between archived milestone-wide progress and the runtime's active-directory denominators. D-290 contains this to `.planning/ROADMAP.md` and `.planning/STATE.md`: the same deterministic inline normalizer runs only after native phase completion in both projection and real workspace, verifies the seven-row/38-plan authority, and sets only the exact Next/status/plan-accounting/handoff/session prose and counter fields. `.planning/state.json`, the D-209 archives, requirements and all other paths remain outside this normalizer. The local phase remains provisional until protected Task 3 completes. `threats_open` remains 0.

## D-291 Transition Security Outcome — 2026-12-02

The D-291 projection and real native transition comparison passed all eleven bounded-write checks. The only real-workspace changes were the authorized ROADMAP, STATE, and `state.json` updates plus native removal of the exact expired milestone lock. D-290 normalization changed only the approved ROADMAP/STATE fields, and `state.json` received no post-edit. Requirements and archived D-209 bytes remained unchanged. The phase transition therefore remains closed under the approved narrow write boundary. Protected-main Task 3 remains pending with same-head review, required contexts, server enforcement, merge, and clean-main confirmation as separate gates; no gate may be bypassed. `threats_open` remains 0.
