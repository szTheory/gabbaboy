---
created: 2026-12-10T00:00:00Z
title: Rename the project from GabbaBoy to GabberBoy
area: planning
severity: minor
files:
  - README.md
  - CMakeLists.txt
  - include/gabbaboy/
  - docs/
  - .planning/
---

## Problem

The owner asked on 2026-12-10 to rename the project from GabbaBoy to GabberBoy. The name appears in the repository identity, CMake project/package names, public header directory (`include/gabbaboy/`), API symbols (`gbb_*` may stay), documentation, release artifacts, and planning records.

## Solution

Plan as a bounded renaming milestone, not an ad-hoc edit: decide whether the rename covers only display/repository naming or also package/include/ABI names; keep historical release artifacts and archived planning bytes unchanged; add a redirect/notice for consumers; update README, CMake, headers, docs, and release automation together; verify installed-package smoke and release pipeline after the change. No action until the owner schedules it.
