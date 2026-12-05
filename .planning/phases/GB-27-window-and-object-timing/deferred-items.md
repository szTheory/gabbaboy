# Deferred Items

- Plan 27-01's initial deviation append was refused because the pre-existing `.planning/WINDOWS.md` JSON entry 20 used the unsupported `resolved` status (the parser reports zero-based entry 19). After the plan closed, the existing record's status was normalized to `fixed`; its resolution evidence and timestamp were preserved, counts were updated, and `gsd-tools windows status` passed. No new deviation rows were required.
