# Phase 26: Fetch-Latched DMG Pixels - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in CONTEXT.md — this log preserves the alternatives considered.

**Date:** 2026-12-04
**Phase:** 26-Fetch-Latched DMG Pixels
**Areas discussed:** supported profile, timing reference and claims, write boundaries, window scope, native-state compatibility

---

## Supported profile

| Option | Description | Selected |
|--------|-------------|----------|
| DMG only | Add fetched pixels to the supported DMG path and preserve CGB behavior. | ✓ |
| All profiles | Change shared rendering for native CGB and compatibility modes too. | |

**Owner's choice:** Follow the assistant's recommendation to keep this phase on the supported DMG profile.
**Notes:** This follows PPU-03 and the D-297 boundaries; no broader compatibility claim is authorized.

## Timing reference and claims

| Option | Description | Selected |
|--------|-------------|----------|
| Pan Docs only | Use its broad fetch and scroll documentation as the only reference. | |
| Netlist model as software reference | Use Pan Docs plus the detailed public-netlist DMG-CPU-B model where it supplies a clear stage/startup contract; label the model as simulated, not physical observation. | ✓ |
| Hardware claim | Treat public material or test output as proof of exact physical DMG behavior. | |

**Owner's choice:** Follow the assistant's recommendation to use the model as bounded software guidance.
**Notes:** Exact hardware truth remains unresolved; a modeled result is not a hardware qualification.

## Same-time writes

| Option | Description | Selected |
|--------|-------------|----------|
| Guess a hardware tie-break | Choose a same-time collision order even when evidence does not establish it. | |
| Claim only supported resolution | Test before/after stage sampling and specify coincident ordering only where the reference is explicit at the modeled resolution. | ✓ |

**Owner's choice:** Follow the assistant's recommendation to keep unresolved coincident writes outside the claims.
**Notes:** The user asked us to handle deep evidence work; no human gameplay is needed for this source/model determination.

## Window scope

| Option | Description | Selected |
|--------|-------------|----------|
| Fetched window data path | Include window map/data selection while keeping current restart/stall timing. | ✓ |
| Full window timing | Add detailed restart and transfer-stall timing in this phase. | |

**Owner's choice:** Follow the assistant's recommendation and leave detailed restart/stall timing for Phase 27.
**Notes:** This preserves the approved roadmap boundary.

## Native-state compatibility

| Option | Description | Selected |
|--------|-------------|----------|
| Migrate version 1 | Infer new fetch/FIFO state from an old coordinate-based queue. | |
| Break to version 2/2 | Reject old state before body application and leave battery persistence unchanged. | ✓ |

**Owner's choice:** Follow D-298, which the owner adopted after the compatibility recommendation.
**Notes:** The old queue lacks the bytes and stage progress required to reconstruct the new state; do not invent a migration.

## the agent's Discretion

- Select the smallest bounded state representation and focused test seams that satisfy the stated contract.
- Keep all evidence automated and independently specified; ask the owner for hands-on play only if a later acceptance criterion cannot be established in software.

## Deferred Ideas

- Window restart/stall and object fetch/stall timing: Phase 27.
- Final milestone CGB regression, performance and corpus qualification: Phase 28.
- Physical hardware timing qualification: outside v0.5 scope and not authorized by this discussion.
