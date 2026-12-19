# Compatibility report self-test fixture

`selftest-report.json` is a synthetic `gabbaboy-compat-report-v1` aggregate. It is not a
measurement of any game and contains no cartridge bytes, save data, capture or private value. It
records the same four-cart synthetic result that `tests/scripts/compat_sweep.py --self-test
--pipeline` produces through the real sweep-to-report path: one refused cart, one uniform picture,
one silent cart and one input-capable cart that reaches sustained. The CI control
(`compat_report_selftest_fixture`) runs `tests/scripts/verify-compat-report.py --check` on this file
so the committed schema, the count invariants and the privacy rules are exercised on every run
without a private corpus or a core.

- schema: `gabbaboy-compat-report-v1`
- capture date: 2026-12-19 UTC
- bytes: 1372 (bound: 4096)
- format: UTF-8 JSON, sorted keys, two-space indent, LF line endings
- sha256: 17da4d71223c9dd130717e7bf1cecb7967bfcfe80792ccd65c8f9c04f32d2dcb

## Synthetic values

`corpus.date`, `corpus.digest`, `corpus.salt_id`, `build.revision` and `build.core_sha256` are
fixed synthetic values, not a real corpus date, corpus digest, salt id, repository revision or core
digest. `build.adapter` is `test` and `build.dirty` is `false`. The counts and the first-fault
histogram match the four-cart pipeline control exactly:

| Bucket | Value |
|---|---|
| highest rung | rung 0: 1, rung 1: 1, rung 3: 1, rung 7: 1 |
| timeout | 0 |
| reference_unavailable | 1 |
| playable_pending | 4 |
| first fault | `refusal:invalid-rom`: 1, `silent_audio`: 1, `uniform`: 1 |

## Sanitization

The fixture is an aggregate only. It carries no per-cart row, filename, title, path, unsalted ROM
digest, cartridge byte, save or capture. The report checker rejects a forbidden key
(`rom_sha256`, `path`, `filename`, `title` and their plurals) and any absolute POSIX or Windows
path anywhere in the document, and it enforces the count invariants.

## What this proves

The checker accepts a valid aggregate and rejects the malformed, private-key and inconsistent
mutants in its self-test. This fixture proves the committed report shape stays checkable in CI; it
does not prove any game runs, and it is never substituted for the first real sweep's aggregate.
