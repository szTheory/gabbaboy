# Release, downloads, and recovery

GabbaBoy v0.3.0 is a limited, bootless software preview with a DMG-CPU-B and a
selected CGB-CPU-E software model. Find the current candidate or published
release under the repository's GitHub Releases page; it is the only record of
what has been published, and this page makes no publication claim for the
version in this tree.
The release notes identify the version and list assets. The package
matrix is Linux x64, macOS arm64, and Windows x64 core archives; the optional
SDL3 player archive is macOS arm64 only. These are tested runner/configuration
combinations, not minimum OS versions, all-architecture promises, or general
platform support floors. The inspected hosted macOS ARM64 core archive, installed
runner, player and bundled SDL declare macOS 15.0 as their minimum deployment target
and were built with the macOS 15.5 SDK. These are build facts for the inspected
artifacts; broader OS compatibility remains untested. This describes those qualified
artifacts; it does not promise support on older macOS releases. The C core itself has
no SDL runtime dependency.

## v0.7.1 preparation

GabbaBoy v0.7.1 is the release being prepared in this tree. It ships the corrected CGB per-scanline
palette fix on top of the v0.7.0 package, so the published tag matches the reviewed source. This page
is preparation guidance; it makes no publication claim for v0.7.1. The release notes link the
[compatibility statement](compatibility.md) and repeat its four labels. The compatibility statement
is a sample of a fixed private corpus, measured before the Phase 38 fixes, not a compatibility
percentage. The v0.7.0 preparation and evidence contract below remains the record for that draft.

## v0.7.0 preparation

GabbaBoy v0.7.0 is the release being prepared in this tree. This page is preparation guidance; it
makes no publication claim for v0.7.0. The release notes link the
[compatibility statement](compatibility.md) and repeat its four labels. The compatibility statement
is a sample of a fixed private corpus, measured before the Phase 38 fixes, not a compatibility
percentage. The v0.4.0 preparation and evidence contract below remains the record for that release.

## v0.4.0 preparation and evidence contract

The last qualified release is v0.3.0. Phase 23 prepares v0.4.0 through the
existing release-please path. This is preparation guidance; no v0.4.0
publication is claimed. Before release, the CMake project version, release-please manifest,
generated `docs/support/v0.4.0.md` ledger, and rendered release notes must all
identify exactly v0.4.0.

The release-notes preface and support ledger share the validated immutable
`tests/data/support-claims-v0.4.json` profile. Render the concise preface from
the exact source revision with
`python3 -I tests/scripts/verify-support-ledger.py --render-release-notes-preface
--claims-version 0.4.0 --rev FULL_SHA --repo . --output PATH`. The existing
release workflow judges the notes with
`python3 -I tests/scripts/verify-v02-adoption.py --release-notes PATH --rev
FULL_SHA`; the checker derives the version and ledger link from that revision.
If either copy changes, regenerate it from the profile and review both outputs.

For v0.4.0, Potion Panic stopped before a source identity was returned: its
creator-linked Codeberg source could not be reached, and exact component grants
plus repository/public-CI scope remain unestablished. µCity 1.3 stopped at the
required `source/engine/hardware.inc` component, which has no identified grant
or notice establishing repository/public-CI scope. Neither candidate was built
or run; no CGB game was admitted. These source/rights-scope outcomes do not
establish a license prohibition.

The CGB-CPU-E native-mode RGB555/PCM result is original-harness-only; its
digests establish repeatability only. They do not establish admitted-game
progress, rendering accuracy, perceptual quality, physical CGB-CPU-E behavior,
CGB mode-3 timing, or general compatibility. Phase 22 is a synthetic
composition tracer and metadata-only assessment: 513 named entries, seven
unresolved real-fixture gates, zero real fixtures admitted, and zero real
fixtures executed. FIXT-01, RIGHTS-01, DIAG-01, DIAG-02, and REL-01 remain
Pending until their separate release evidence is accepted.

The established product matrix remains Linux x64, macOS arm64, and Windows x64
core archives, plus the macOS arm64 player. In the inspected macOS ARM64
artifacts, macOS 15.0 is the minimum deployment target and the build used the
macOS 15.5 SDK; those inspected values are not broader compatibility floors.
No Linux or Windows packaged-player game smoke is claimed; the player is
macOS arm64 only.
Artifacts are unsigned and not notarized. Checksums and source binding identify
bytes; they are not signing or notarization. Save states load only in the exact
GabbaBoy release that wrote them. Host mode is POSIX-only, and Windows refuses
`--save-dir`. The deterministic instruction-count gate and native realtime
floor remain blocking; paired wall-clock timing is advisory and cannot approve
a release.

Follow the existing exact-head sequence: **H → R1 → W → R2 → nightly → pre-tag
gate**. H is the regenerated version-PR head with its required checks green; R1
is the rehearsal at H; W is a window-only commit containing the active content
digests; R2, nightly replay, and pre-tag checks run after the rehearsal branch
fast-forwards to W. The window is valid only while source, generated notes,
ledger, release-please body, main base, and run identities remain bound. A note
or body regeneration, moved tag, or changed source invalidates the window and
keeps the release on hold until the sequence is regenerated and repeated.

R1 and R2 are source-side rehearsal evidence. After tagging, the existing
trusted release path must still build, attach, download, and verify the real
core and player archive bytes, installed consumers, notices, and fixture
exclusion before the draft can be published. A successful rehearsal or a local
build does not replace those downloaded-byte checks.

If v0.4.0 notes omit a required disclosure, keep the draft unpublished. Carry a
reviewed correction in a non-releasable main pull request, then run the full
offline lifecycle replay and retry-readback controls before any draft change.
The captured v0.3.0 draft-note repair below records one incident; it is not a
v0.4.0 repair recipe or authorization. Any moved tag or source is a hold that
requires an explicitly approved current recovery procedure.

## Source archives and product packages

GitHub generated source archives retain the admitted licensed fixtures and
their notices, because they are a snapshot of the whole repository tree. Those
third-party and author-test ROMs are repository test fixtures: they are listed
with their rights and digests in
[`THIRD_PARTY_NOTICES.md`](../THIRD_PARTY_NOTICES.md). The installed and downloaded
product packages remain fixture-free: they carry only the original
project-authored tracer, visible demo and MBC1 continuation fixtures, and a
policy scan fails a package that contains any other fixture ROM. A source
archive therefore answers "what may I rebuild and test", and a product package
answers "what do I run"; neither is a substitute for the other.

## Verify and unpack

Download the asset for your runner and its matching `.sha256` file where
provided. Before extraction, compute the archive digest with `shasum -a 256`
on macOS or `sha256sum` on Linux, then compare its 64-hex value with the
matching sidecar. These sidecars contain only the digest, not the filename
record required by `sha256sum --check`. The release's candidate/platform
manifest, build receipts, and `support-ledger.json` (named
`support-ledger-v0.1.0.json` on v0.1.0) provide additional provenance; compare
each asset name and digest with the downloaded bytes.

Native proof comes in two kinds that are kept apart. The installed-prefix check
installs the build, relocates the prefix and runs C and C++ consumers against
it, which shows that the package layout works. The downloaded-asset check runs
the same consumers against the release archive's own bytes after download,
which shows that the distributed file works. A passing installed-prefix check
does not stand in for the downloaded-asset check.

The tagged release evidence is bound to the exact tag and source revision:
`support-ledger.json` binds the applicable ledger blob and the fresh corpus
receipt, and `v02-performance-receipt.json` records the paired v0.1.0
comparison for that source. The bounded fuzz campaign receipt
`v02-fuzz-receipt.json` is a release requirement that is attached only after an
actual campaign passes on the exact source; no fuzz campaign result is claimed
by this document. The support
sidecar is generated after the tag. It records the exact source SHA and the
Git blob digest of the applicable tagged ledger, plus fixture and corpus
identity. A release binds the newest `docs/support/vX.Y.Z.md` at or below its
own version: ledgers are added when the support scope changes, so a fixes-only
patch release (for example v0.1.1 or v0.1.2) binds the unchanged
[`docs/support/v0.1.0.md`](support/v0.1.0.md) and records both versions.
The source ledger intentionally does not contain its future commit SHA, so its
own source can be reviewed before tagging without a self-reference.

The `v02-*` evidence names are the evidence-schema family. Receipts bind by
their `tag` and `source_sha` fields, not by filename; a version-neutral rename
belongs on the v0.4 roadmap.

## Support-ledger generator and managed inputs

`python3 -I tests/scripts/verify-support-ledger.py --write-current --receipt
build/cgb-corpus-receipt.json` renders the versioned support ledger for the
tree's own version. The historical performance disclosure below is part of that
generator output, not prose added afterwards: its facts live in
[`tests/data/release-disclosure.json`](../tests/data/release-disclosure.json)
and are rendered into every generated ledger. The input is validated before it
is used. Every field is classified, and the candidate and baseline source
identities must be the commits of the `v0.2.0` and `v0.1.0` tags, and the
fixture digest must be the candidate-source blob's digest, all read from Git
objects. A current advisory interpretation is rendered only for ledgers after
the last tagged one (v0.2.1); it states that paired wall-clock timing is
advisory and that the instruction-count ratio and realtime floor remain
blocking. It never rewrites the historical metric.

To preview without touching a tracked file, add `--output PATH`; the default
target is refused when that version already has its tag, because a tagged
ledger's bytes are historical. A generated ledger is accepted only if
rendering its own structured data reproduces its exact bytes, so a hand edit
(including a hand-inserted disclosure) is rejected.

```sh
python3 -I tests/scripts/verify-support-ledger.py --check-disclosure
python3 -I tests/scripts/verify-support-ledger.py --self-test-disclosure
```

The first command requires the tracked v0.2.0 and v0.2.1 ledgers to be exact
generator output, the v0.2.1 ledger to equal its tag blob, and the adoption
verifier to accept the result. The second runs omission, altered-value,
unbound-source, handwritten-bypass and tagged-rewrite controls. Both run as the
`release_disclosure_generator` and `release_disclosure_controls` tests.

## Version-PR content window

A version PR is generated content. release-please rewrites `CHANGELOG.md`, the
version files and the PR body, and the support ledger is rendered from the
managed generator inputs above. A short review freeze therefore protects exact
content, never elapsed time: no clock, expiry or run counter appears in the
record or in any proof of it.

The freeze begins only after the managed outputs are generated and the checks
and rehearsal are green on one exact head. It ends immediately when main, the
source tree, the release notes, a generator input or the regenerated PR body
changes. Only the window record itself may differ between the reviewed head and
the revision being merged. The window is reopened only by regenerating the
managed outputs, recomputing the digests and rerunning the exact-head required
checks and rehearsal. Required checks are never disabled, and release-note paths
are never excluded wholesale, to make a window easier to hold.

The record is [`tests/data/version-window.json`](../tests/data/version-window.json).
In normal development it is the inactive example: every window field is null and
the record cannot assert a frozen identity or release readiness. An active record
carries the release version, the frozen head and main base, the SHA-256 of each
managed generator input (the disclosure input, the ledger generator and the
release-please configuration), the SHA-256 of each regenerated file (the ledger,
`CHANGELOG.md` and the manifest) and of the PR body, and the exact-head review and
rehearsal run identities.

To pin the generated version — for example when a fix has landed with a `feat`
commit type that would otherwise select a minor bump — land one commit on `main`
that changes a tracked file and carries a `Release-As: X.Y.Z` footer. The footer
applies to that next generated version only. An empty commit cannot carry it:
release-please assigns commits to a package path by the files they change, so a
commit with no changed files is never considered for the release.

```sh
# draft the digests of a freshly regenerated head, then fill in the run identities
python3 -I tests/scripts/verify-version-window.py --rev HEAD_SHA --base MAIN_SHA \
  --body pr-body.md --pull-request N --ci-run-id ID --rehearsal-run-id ID --digest
# judge the committed record at the revision about to merge
python3 -I tests/scripts/verify-version-window.py --rev REV_SHA --base MAIN_SHA \
  --check tests/data/version-window.json --body pr-body.md
```

The PR body is compared after normalizing line endings and trailing newlines
(`gh`, the API and the web editor differ in both); every other byte of it is
reviewed content.

`--rev` and `--base` are full 40-hex commits. The record, the generator inputs and
the regenerated files are read from Git objects at `--rev`, so the working tree
is never a fallback. The checker proves content bindings only; the recorded run
identities name hosted evidence that the required checks on the exact head, not
this script, authenticate. The `release_window_contract` and
`release_window_controls` tests cover the tracked record and the body-overwrite,
stale-head, stale-input, changed-path, regeneration-mismatch and revalidation
cases.

### Production regeneration route and operator sequence

The `version-window` job in `.github/workflows/release-please.yml` runs after the
`release` job, on every push to main, so it judges the version PR that
release-please has just regenerated. With no open version PR, or with the
inactive record (the normal state), it passes and the existing release policy is
unchanged. With an active record it runs the checker from the trusted main
commit against the version-PR head, which is checked out as data and never
executed, and the job fails while the freeze is broken. It cannot be skipped by
a failed release job, a paths filter on the trigger, a masked failure
(`|| true`, `continue-on-error`) or a path exclusion in
`release-please-config.json`; `.github/scripts/verify-workflow-policy.py`
enforces each of these. A regenerated body, a moved main or any changed source,
release note or generator input therefore invalidates the old reviewed digests
rather than preserving stale hand edits. Phase 17 does not open, regenerate or
merge a live version PR and ships only the inactive record.

For a future version PR, follow the D-17/D-18/D-26 order:

1. Let release-please regenerate the version PR, render the versioned ledger,
   pins, links and notes preface, then run the required checks on that exact
   head H.
2. Run R1 on `rehearsal/vX.Y.Z` at H. After it completes, run `--digest` for H,
   the main base and the PR body; commit only the resulting
   `tests/data/version-window.json` as W.
3. Fast-forward the rehearsal branch to W, then run R2, nightly replay and the
   required checks at W. Run `--check` against the current main before merge.
4. Merge only with the D-18 pre-tag gate green and tree equality between the
   reviewed version PR and W. After tagging, the release and nightly gates also
   require the version-PR head and merge-time bindings to match.
5. Any changed source, generated content, PR body, main base or run identity
   reopens the work: regenerate and repeat the sequence at the new exact head.

The `version-pr-gate` is not a required check until the repository owner
configures it in branch protection. Phase 19-07 enforces the corresponding
pre-tag merge discipline in its scripted precondition; do not infer that branch
protection enforces this gate.

The six former `release_bound` timeout rows have been replaced by verified
normal citations. Four rehearsal rows use tree-equal citations whose commits
and trees are checked from the release checkout; the two release workflow rows
cite merged PR evidence and are not object-read. Before publishing a qualified release, run
the release-head policy check from a fresh heads-and-tags checkout and require
zero provisional rows.

## Evidence lifecycle and its local replay

The attach, platform-manifest, final-gate and publication steps of
`.github/workflows/release.yml` are the modes of
`.github/scripts/release-evidence-lifecycle.sh` (`attach-evidence`,
`validate-evidence`, `build-manifest`, `validate-draft`, `final-gate`,
`nightly-gate`, `publish-draft`). The workflow runs each from the trusted checkout, and the
workflow policy judges every call as the body that runs, so the extracted code
cannot be unused, misplaced or run from the tagged tree.

`tests/scripts/verify-release-lifecycle.py` replays that lifecycle before a tag
exists. It runs the production script and gates from a non-git workspace for the
attacher and from a tag checkout for the judge jobs, with `GH_REPO` explicit,
against a `gh` stand-in that serves response shapes taken from the sanitized
captures in `tests/data/release-api/` (see its `SOURCES.md` for endpoints,
sanitization and digest) and refuses any endpoint, repository, flag, mutation or
reshaped response it was not told about. The publish command is intercepted and
recorded as a decision; nothing reaches the network or a real tag, release or
asset. The replay proves deterministic logic. It does not prove live GitHub
permissions, hosted runner behavior, or the real corpus, fuzz, performance and
archive owner validators (the delivery self-test runs those).

On a retry the evidence a failed attempt already attached is downloaded and
judged first by `verify-release-gates.sh --check-attached-evidence`. Its
identity and consistency check covers the tag and source identity, the
sidecar's binding to the attached corpus receipt, each digest GitHub reports,
and the allowed inventory. Only then do the identical attached bytes replace
the regenerated run-specific copies; nothing is uploaded, replaced or deleted,
and a refusal leaves the regenerated evidence untouched.
The platform-manifest step accepts the final receipts of an earlier attempt, so a
retry that stopped after the final upload can reach the publish job, whose
recovery decision then compares them byte for byte.

The test inventory behind those receipts has two platform ledgers.
`tests/expected-tests-windows.txt` is the positive Windows ledger: the Windows
lane proves exactly those names, and `tests/posix-only-tests.txt` records each
name the platform does not run together with its reason. A pull-request lane
stops at its first failing test so the failure is reported early; qualification
and release runs stay complete, because a receipt is assembled only from a full
inventory.

## Owner approval of a deterministic Ir exception and the nightly replay gate

Two gates live in `tests/scripts/verify-release-gates.py` (stdlib only, refuses
`python -O`, every refusal is `REJECT code: reason` with exit 1).

**Ir exception approval.** Ordinary advisory paired timing never needs an
approval and no approval can excuse a wrong correctness digest, a failed safety
check or a realtime miss: `verify-perf-gate.py` still judges all of those. The
only approvable event is a deliberate widening of `ir_ratio_limit`. The
evaluator writes the exact measurement the owner approves
(`--evaluate ... --emit-exception-measurement FILE`, which still refuses the
unapproved widening), `verify-release-gates.py --digest --measurement FILE`
prints its full canonical digest, and the owner comments on the recorded review
issue with the exact wording the gate derives from the decision (the full
digest, the approved limit, the accepted cause and its reference, and the
per-ROM ratio bands). `--review-approval --comment-json FILE --decision FILE
--measurement FILE --rev SHA [--repository OWNER/REPO] [--output FILE
--exception-receipt FILE]` requires `author_association` `OWNER`, a review
issue, comment link and approving login in the expected repository (the
`--repository` argument, `$GITHUB_REPOSITORY` on hosted runs and
`szTheory/gabbaboy` otherwise; never a repository the decision file names, since
any repository's owner is `OWNER` there), the stored issue URL and number, a comment newer
than the issue, empty owner fields, a measurement taken at `--rev`, and that
exact wording (a wrong, prefix-only or absent digest, a changed cause, limit or
band all refuse). Only after every check does it copy the verified comment's
identity, link and time into new files; the input is never edited and a refusal
writes nothing. `tests/scripts/run-perf-gate.sh --gate` is the production path:
with the two exception environment variables named in its header set (the saved
owner comment and the decision file) it asks the gate for the receipt and hands
only that receipt to the ratchet. No workflow sets those variables, and
`verify-workflow-policy.py` refuses any workflow file that names them (or assigns
`GITHUB_REPOSITORY`), so a hosted run fails closed for a widened limit; there is
no trusted step that fetches the owner comment from the API.

**Nightly replay gate.** Before the one publication transition the
`nightly-gate` lifecycle mode runs `--nightly-gate --runs-json FILE --run-json
FILE --head SHA --output FILE [--rev SHA --branch NAME]` on saved `gh run list`
and `gh run view` JSON. The head is the rehearsed head proved to have the
tagged tree. The newest eligible `nightly-asan` run at that head must be
completed with success and its `asan-full-replay` job must have succeeded (a
skipped job does not count). A newer red or in-progress run at the head, a
newer run at another head, no run at the head, a different tree than the tagged
source and out-of-order timestamps all refuse, and the source-bound receipt is
written exclusively and on success alone. `verify-state-contract.py --boundary
--rev SHA` reads a phase boundary (plans, summaries, requirements, route flags,
receipt timestamps and the Phase 16 receipts) from that one commit and never
from the live tree or later ancestry.

The six former `release_bound` timeout rows have been replaced by verified
normal citations. Four rehearsal rows use tree-equal citations whose commits
and trees are checked from the release checkout; the two release workflow rows
cite merged PR evidence and are not object-read. Before publishing a qualified release, run
the release-head policy check from a fresh heads-and-tags checkout and require
zero provisional rows.

## Performance measurement and qualification

The v0.2.0 DMG paired performance comparison is historical evidence: it reported
the candidate as **+14.86% slower than v0.1.0 with a ±1.62% margin**. Keep that
result separate from any fresh measurement; it is not a current approval or a
substitute for rerunning the benchmark on the candidate source.

The archived v0.2.0 performance receipt compares candidate source
`ab301aa69b1f085050fd66bf7b1378863a0821f2` with baseline source
`e30d168f7fc61de8db0a3801e7b1736362912cb7`. It measures workload
`original-wram-tracer-1m-half-dots-v1` on DMG-CPU-B using
`fixtures/tracer/tracer.gb` (SHA-256
`ded6a499118b57539710892d58b4d7ced2269f08d447eed1451201d8ad65ec8d`), a
1,000,000 half-dot budget, and correctness digest `4c7a57ff3d50d228`. The
Linux x86_64 run used 30 paired samples after 3 warmups and recorded
**+14.86% slower** with an approximate 95% mean margin of ±1.62%; its
historical disposition was `accepted-with-disclosed-regression`. This
source-bound result describes that historical comparison only. It is not a
current approval, fresh result, or equivalent-speed claim.

The hosted instruction-count gate (cachegrind Ir against a v0.2.0 build made in
the same job) is a regression tripwire, not a performance claim; its blind spots
and rejection codes are in the limitation note in
[`tests/baseline/perf-gate-v1.txt`](../tests/baseline/perf-gate-v1.txt).

Start a fresh measurement from the checkout being evaluated:

```sh
bash tests/scripts/measure-release-baseline.sh --qualify-v02 \
  --output /tmp/v02-performance-measurement.json
```

The receipt records baseline and candidate revisions, build and compiler
identities, hardware class, the frozen workload and output digest, warmups,
paired samples, and uncertainty. The existing regression trigger is unchanged:
the median must exceed 105% of baseline and remain above 100% after subtracting
the approximate 95% mean margin. If it does not fire, the producer exits zero
and writes an untriggered receipt. If it fires, the producer writes a schema-v2
`pending-investigation` measurement and exits nonzero. A supplied
`--review-regression` note is retained only as a compatibility argument for
existing callers; its prose is untrusted and cannot qualify a triggered result.

Only a separately recorded decision from an actual independent reviewer can
turn that exact pending measurement into a qualifying receipt. Keep the review
record outside the source checkout. It must identify the decision and reviewer,
link the review record, state its timestamp and rationale, and bind the full
canonical measurement receipt digest, source pair, workload, measured summary,
and uncertainty. After the independent reviewer has recorded a decision, apply
that file and verify the resulting receipt:

```sh
python3 -I tests/scripts/verify-v02-performance.py --apply-decision \
  --measurement /tmp/v02-performance-measurement.json \
  --decision /secure/review/performance-decision.json \
  --output /tmp/v02-performance-qualified.json
python3 -I tests/scripts/verify-v02-performance.py --verify \
  /tmp/v02-performance-qualified.json
```

The qualified receipt retains the original pending measurement and checks that
the decision still matches its receipt digest and evidence. The verifier checks
the supplied review record's shape and bindings; it cannot authenticate the
reviewer's identity or prove that an external link represents a real
independent review. Do not create a review record on a reviewer's behalf or use
a self-test fixture as approval.

The release rehearsal does not create an independent-review decision. A run
whose paired measurement is `pending-investigation` retains that measurement as
an artifact (`if: always()`, seven days). The current
`release-rehearsal.yml` manual dispatch accepts no inputs, so it cannot receive
`measurement_run_id` or `performance_decision`; `release-please.yml` dispatch
inputs are only for retrying an existing unpublished draft. A locally applied
decision result is not hosted release evidence by itself. The release
workflow reuses only a qualifying receipt produced by its trusted path at the
same tree, or it measures afresh and applies the same thresholds.

The release workflow may reuse the performance receipt of a rehearsal run instead
of measuring again, but only under a judge it takes from the trusted workflow
revision. It considers the newest successful run of `release-rehearsal.yml` on
`rehearsal/vX.Y.Z` and requires a push or manual dispatch of this repository (no
fork), a completed successful conclusion, and a head that is the tagged commit or
has exactly the tagged tree, proved from git objects. It then requires the one
artifact that exact run and attempt uploaded. If the newest run is stale or any
check fails, the release measures afresh and never falls back to an older run or
trusts a branch or artifact name alone.

`release.yml` reuses that qualified receipt for the paired gate only when
`python3 -I tests/scripts/verify-v02-performance.py --verify-reuse PATH --tag-tree TREE`
accepts it, which requires a fully verified `passed` receipt whose measured
candidate tree equals the tag's tree (`reuse-tree-mismatch` otherwise). A
missing, expired, pending or unequal-tree receipt means the release measures
fresh, exactly as before. The paired wall-clock gate and its trigger thresholds
are unchanged.

The attach and evidence gate applies the same rule. `verify-v02-delivery.py
--check-evidence` accepts a performance receipt whose candidate SHA differs
from the tag source (a rehearsal head is never an ancestor of a squash-merged
tag) only when the receipt's `candidate.tree_sha` and the tree of the commit it
names both equal the tag source's tree, and the performance owner's
`--verify-reuse PATH --tag-tree TREE` then accepts it as a fully verified
`passed` receipt. A different tree, a pending or unqualified receipt, a
tampered decision or digest, or a missing receipt is rejected
(`performance-binding` or `owner-performance`). A fresh measurement taken
inside the release would re-trigger the review with a digest no earlier
decision binds, so the supported route is: measure in the rehearsal, record the
independent decision, qualify through the rehearsal, then tag a source with the
same tree.

An `evidence-reuse.json` record beside the evidence remains accepted for the
ancestor route (a justified producer SHA that is an ancestor of the tag source
with every covered input unchanged). No workflow produces it; it is kept for a
hand-reviewed ancestor case and takes precedence over tree equality when
present.

Schema-v1 receipts can be inspected only with
`python3 -I tests/scripts/verify-v02-performance.py --verify-historical PATH`.
That mode identifies legacy evidence as historical and pins it to the original
v0.2.0 source; it cannot satisfy current qualification. The regular `--verify`
mode accepts current schema-v2 receipts only.

Extract an archive into a new directory. Keep the core's `include`, `lib`, and
CMake package metadata together; configure consumers with
`-DCMAKE_PREFIX_PATH=<that-prefix>` and link `GabbaBoy::core`. The installed C
example in [`native-integration.md`](native-integration.md) shows instance
ownership, half-dot bounded execution, timestamped input, caller-owned frame
and audio buffers, and host-managed battery import/export. It is designed to
build and run outside the source and build trees. For source builds, follow the
top-level [build instructions](../README.md); SDL is only needed for the
optional player.

## Trust and macOS launch state

The macOS player is a command-line `.tar.gz` package, not a disk-image installer
or signed app bundle. The release is unsigned and not notarized unless its
release record explicitly reports successful verification of the exact final
bytes. A successful compile or smoke test does not establish Apple signing or
notarization. macOS security policy may warn or refuse execution of a
downloaded unsigned binary. Do not disable Gatekeeper globally. If policy
blocks the binary, use a locally built trusted binary or request a properly
signed release; the project does not claim a universal bypass procedure.

The package smoke uses SDL dummy audio/video and an offscreen software renderer.
It exercises the documented software path, including guest input, frame/audio
delivery, and save continuation; it does not establish physical-device,
perceptual, or hardware equivalence.

## Saves, upgrades, rollback, and recovery

The C core owns emulated cartridge RAM only. The embedding host owns save-file
location, format, validation, backup, and atomic replacement. The example
documents these responsibilities and transfers exactly the byte count
reported by `gbb_battery_size`; the core does not read or write files.

The SDL player stores identity-bound battery saves in its per-user preferences
directory. Before an upgrade, quit the player cleanly and back up the
preference directory. Keep the backup until the new version opens the
same ROM and confirms progress. If rolling back, quit first and restore the
matching backup; do not run two writers against one save. The player's save
envelope is versioned and tied to the exact ROM bytes. A malformed or
wrong-identity save is preserved under a recovery name when safe preservation
succeeds; the player starts with fresh RAM and shows a warning instead of
silently importing it. Recovery files are not automatically loaded. See
[`cartridge-and-saves.md`](cartridge-and-saves.md) for the envelope and
recovery limits.

Player slots and the undo file are local state snapshots; slots and the undo
file do not survive an upgrade. Battery saves and host raw `.sav` files remain
the cross-version persistence path, subject to each format's documented ROM
identity and import rules.

If a final save fails, the player pauses quit, reset, or ROM replacement and
offers retry, continue without saving, or cancel. Continuing without saving
may lose recent progress. Cancel keeps the session available for another save
attempt. See [`preview.md`](preview.md) for controls and player behavior.

## Support and troubleshooting

The earlier [support ledger](support/v0.4.0.md) records the bootless
DMG-CPU-B and CGB-CPU-E software models, the cartridge and save matrix, the
CGB test-ROM corpus rows, exclusions, and known issues; the earlier
[v0.1.0 ledger](support/v0.1.0.md) remains the record for that release. The
CGB corpus is a bounded set of test ROMs; its counts are software-model
results, not a game compatibility percentage. No CGB game-level evidence
exists. Physical CGB-E remains UNKNOWN/POLICY, and there are no physical DMG
observations and no broad game-library claim. Do not infer a minimum OS from a
runner label or one successful build.

- **Package not found by CMake:** point `CMAKE_PREFIX_PATH` at the extracted
  install prefix and keep its directory layout intact.
- **ROM rejected:** check the exact supported cartridge scope in
  [`cartridge-and-saves.md`](cartridge-and-saves.md); the file picker filter is
  not a compatibility promise.
- **No player audio:** check the player status/help. If no output device opens,
  the player discards and counts PCM while guest execution continues. Dummy
  audio is only a test backend.
- **Save warning or lock conflict:** close other GabbaBoy processes. Copy any
  recovery file before inspecting it; malformed records are not auto-loaded.
  Do not replace a save while another process is using it.
- **Unsigned player blocked:** use a local trusted build or await a signed
  release. Do not disable system security globally.
- **Unexpected behavior:** retain the version, platform, asset name and
  checksum, and report the issue through the repository's normal issue
  process. Never attach commercial ROMs, save files containing private data,
  or secrets.

Before a version PR is merged, push a `rehearsal/vX.Y.Z` branch, where `X.Y.Z`
is the tree's own version (CMake `project` VERSION, which must equal the
release-please manifest), to run `.github/workflows/release-rehearsal.yml`. The
workflow derives its runner-local tag from the branch name and refuses any other
ref or a ref for another version. It executes the corpus, support
sidecar, fuzz, paired performance, relocated-consumer and source-archive
producers on that commit with a read-only token and a runner-local tag, and it
never creates a tag, release or upload. It does not exercise the draft-bound
download, attach, final gate or publish steps. The fuzz producer takes the
qualified commit from an explicit source-commit variable because `GITHUB_SHA` is
runner-owned and cannot be overridden by a step.

Privilege is split so tagged code never holds release write authority for the
v0.2 evidence. The corpus and performance producers run tagged build, test and
measurement code with `contents: read`, no GitHub token in their environment and
no persisted checkout credential, and retain their receipts as run artifacts.
The two paired-performance producers additionally hold `actions: read`, with the
token in one `gh` step that fetches a pending measurement and runs no tagged
code; the step that applies a decision has no token.
The fuzz job executes no tagged code: it reads the completed exact-source
`ci.yml` push campaign through the trusted validator, and fails with a named
limitation when no such completed campaign exists. A separate attacher holds the
only write token for that evidence, runs no checked-out code, and attaches the
retained bytes without replacing an asset. The manifest and publisher jobs run
the release gate and delivery validators from a trusted checkout of the workflow
revision, with the tagged tree as data. The Linux, macOS and Windows candidate
jobs, the manifest job and the publisher still hold write authority while they
build, download or judge the tagged tree; that residual is named in
`.github/scripts/verify-workflow-policy.py`, which is enforced as an exact set
and is not a claim of closure. The policy judge, which reads workflows as data
and proves each required command is reachable and fatal (comments, `echo`, dead
branches, `|| true` and `continue-on-error` do not count), runs from the
default branch in the rehearsal `judge` job and as part of
`bash .github/scripts/verify-release-gates.sh --self-test`. Shared unprivileged
setup is `.github/scripts/produce-release-evidence.sh`.

The version PR is the final review point for `CHANGELOG.md`; release-please may
update it there. Its rendered release notes are checked with
`python3 -I tests/scripts/verify-v02-adoption.py --release-notes PATH`, which
requires the exact version, the sentence "No CGB game-level evidence exists.",
the unsigned/not-notarized statement and a link to the exact-version ledger. The merged, tagged changelog and that tag's release notes are
the public notes. The candidate is kept as one unpublished draft while exact
tag bytes are built, attached, downloaded, and smoked. Publication is a single
gated transition after all required checks and downloaded-byte tests pass.
Retries can reuse only that same draft, tag, source SHA, and previously
qualified byte-identical assets.

## Recovering lost v0.3.0 draft notes

If release-please creates a draft whose generated notes omit required
disclosures, keep the release on hold and carry the correction in one reviewed,
non-releasable corrective main pull request before touching the draft. Run the
full offline release-lifecycle replay and retry readback controls against that
exact corrective revision first. Do not change release workflows, product
source, version-window data, policy pins, or performance limits as part of the
notes correction.

For the captured v0.3.0 failure, product source **S** is
`a3f3390451f9a893aa47475f15a722ada86daaa6`. Build the repair from the exact
`## [0.3.0]` section in `S:CHANGELOG.md`, preserving its UTF-8 bytes and
replacing only the URL `docs/support/v0.3.0.md` in the single `support ledger`
link with `https://github.com/szTheory/gabbaboy/blob/v0.3.0/docs/support/v0.3.0.md`.
Keep the link label and every other byte unchanged.
The original section SHA-256 is
`187fb676dc1717e6582aa16f27a26f3932c29f29b5049aa3d59ecebdb934a4be`; the
repaired section SHA-256 is
`ab81ea7e6164964957a13676060f8741095635127a5afa19d8e8f90f4c2a6784`. Check
both values against the recovery fixture and run the unchanged adoption checker
on the failed body, original tagged section, and repaired section. The failed
body must refuse for its missing disclosures; both tagged-section forms must
pass.

### Historical first body-only attempt

This is the original attempted body-only repair for this draft; it is historical guidance only.
Do not repeat it for this release ID. At the time, the operator confirmed that the
existing release ID, tag, target source S, draft and prerelease flags, publication
time, and empty asset list matched the captured failure. The attempted PATCH request contains only the `body` field with the repaired bytes. The planned
readback required the body digest to match the repaired-section digest while the
release ID, tag, target source, state, and assets remained unchanged. The
following incident records the actual HTTP 200 response, which did not preserve
the tag association. See GitHub's
[Update a release API](https://docs.github.com/en/rest/releases/releases#update-a-release)
for the endpoint contract used in that historical attempt.

If any post-PATCH tag or state differs, hold and use a separately approved restoration procedure before retrying.
Do not dispatch while state differs. For this draft, use only the separately
approved tag-only restoration recorded in the incident below; do not repeat the
body-only request.

### Captured tag-association incident

The first body-only PATCH for this draft returned HTTP 200 and installed the
repaired notes, but its response changed `tag_name` from `v0.3.0` to
`untagged-bff38b7645da850c79be`. The existing lifecycle guard refused before dispatch
because the same unpublished draft no longer had its expected tag association.
The sanitized actual request and response digests and the refused outcome are
pinned by `v030-draft-association-restoration.json` and its `SOURCES.md` section.

A D132 read-only preflight then stopped with a `TypeError` before any PATCH.
GitHub returns release `body` as a JSON string. The private recovery operator
must convert that decoded string to bytes with
`release.body.encode("utf-8")` before calling the byte-based production adoption
checker, both before mutation and after readback. The public `verify-v02-adoption.py` CLI continues to read a UTF-8 file as bytes.
Both bridge checks bind to the same repaired-body digest, so the tag repair
cannot silently change the release notes.

For this captured incident only, the owner-approved restoration used the same
release ID and the exact one-field request `{"tag_name":"v0.3.0"}`. The actual
PATCH returned HTTP 200. The independent readback confirmed main G, Git tag S,
one release-list association for the same ID, an empty asset list, and the CLI's
draft/non-prerelease state. The nine-field release projection is
`id`, `tag_name`, `target_commitish`, `name`, `body`, `draft`, `prerelease`,
`published_at`, and `assets`: only the expected `tag_name` changed; the other
eight guarded fields, including the exact UTF-8 body, stayed unchanged.

The existing offline lifecycle controls reproduce the body-only drift and
refuse dispatch until same-ID tag restoration succeeds. They then model the
original exact retry request once. Those in-memory transport controls are
separate from the actual GitHub observations and do not simulate a successful
hosted workflow. The actual restoration operator recorded no dispatch and
does not claim a successful release publication or phase completion. Complete
the separately authorized retry and its normal downloaded-byte/readback gates
before claiming the release is complete.

The corrective workflow revision **G** is the actual main commit that contains
the reviewed fix; it must be a non-empty, allowlisted descendant of S. Record
API run and job heads as G, and keep the tag, downloaded receipt, evidence, and
pre-publish inventory bound to S. This control-plane/product-source split is
valid only with the explicit captured request and actual run, jobs, artifact,
receipt, and tag-object proof. Do not infer retry mode from `run_attempt`.

After confirming main is still G, the same draft remains unpublished, and no
competing release run is active, dispatch `release-please.yml` on `main` once
with `retry=true`, `tag_name=v0.3.0`, `source_sha=S`, and the existing release
ID. Keep the dispatch request and actual API response with private recovery
evidence. See GitHub's
[Create a workflow dispatch event API](https://docs.github.com/en/rest/actions/workflows#create-a-workflow-dispatch-event)
for the endpoint contract. If the retry fails again or any precondition has
moved, stop and preserve the hold; do not edit the notes or dispatch again.
