# Phase 41: CGB OAM DMA follow-ups. Names registered here are also listed in tests/expected-tests.txt.

# docs/state-format.md must name the behaviour version the core actually writes.
set(GBB_STATE_DOC_VERSION_CHECKER "${PROJECT_SOURCE_DIR}/tests/scripts/verify-state-doc-version.py")
add_test(NAME state_doc_behaviour_version
  COMMAND "${Python3_EXECUTABLE}" -I "${GBB_STATE_DOC_VERSION_CHECKER}"
    --rev "${GBB_STATE_SOURCE_REV}" --repo "${PROJECT_SOURCE_DIR}")
add_test(NAME state_doc_behaviour_version_selftest
  COMMAND "${Python3_EXECUTABLE}" -I "${GBB_STATE_DOC_VERSION_CHECKER}" --self-test)
