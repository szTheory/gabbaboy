# Deferred Items

- The cross-phase `.planning/WINDOWS.md` append could not record this plan's unrun reproduction verification: `gsd_run windows append` rejected the pre-existing entry 19 because its status is `resolved`. The ledger was left untouched. Repair the existing ledger schema before retrying the append; this is outside GB-25-01 scope.
