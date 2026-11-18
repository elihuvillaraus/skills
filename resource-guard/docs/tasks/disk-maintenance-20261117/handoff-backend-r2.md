# US002 backend R2 — exact namespace under APFS

Read final P1 spec and evidence/cleanup-backend-evaluation.md. Sources frozen; main173 and fallback33 reported green. ClientR2 independently approved. Root added three-line disco limpieza dispatch after backend freeze; preserve it.

Independent evaluator reproduced three actual case-insensitive APFS failures (same bug class):

1. During purge after first unlink, rename nested→NESTED. stat by old name and FD identity still resolve alias; all four entries purged and complete. Exact linkage/spelling must be checked before further effects.
2. policy.open_child sees literal .next, then .next→.NEXT is renamed inside first stat. stat/open by alias still matches identity and returns FD. Verify real descriptor name after open.
3. Rename ancestor projects→PROJECTS above approved project parent after first unlink. Immediate parent IDs remain stable; all five entries purged and complete. Check the entire authorized ancestor namespace, not just immediate parent timestamp.

Darwin F_GETPATH(50) was observed returning actual NESTED for held-before-rename and open-by-alias descriptors. Use careful descriptor-path verification, normalizing only verified standard macOS firmlink aliases (/System/Volumes/Data versus /Users), not arbitrary aliases or case folding of authorized names. Keep Unicode normalization consistent while preserving case. Avoid rescanning huge directory listings per file. Existing purge_entry remains the only mutator.

Ownership: resource_cleanup_policy.py, resource_storage.py, test_cleanup_backend.py or a new focused test file. Do not edit recursos.py, client, build, docs, or user data. TDD red with actual owned APFS fixtures first; main/fallback targeted tests nice15/timeout120 only. No full suite, service, app, activation or real purge. Parent will independently verify and stage the bundle. FDA and data approval remain pending.
