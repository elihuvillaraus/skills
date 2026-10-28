# US002 implementation handoff

RALPH_READY_FOR_EVAL

## Changes

`native/Sources/ProjectViews.swift` now uses a native selectable and sortable project table with separate project/folder, equipment CPU, RSS, and process-count columns. Known folders, shared origins, and unknown origins use distinct SF Symbols. The full project chooser occupies the available region when no project is selected. Selecting a project exposes a vertically resizable project/member split with balanced initial sizing. Member identities and process selection remain owned by the existing ResourceStore and ResourceTable.

`ProjectInspectorView` supplies the selected project identity, original selectable path, copy/Finder controls, provider list, measured count, CPU/RSS, interval dates, repository path, and measurement limitations. Original shared-RSS and mixed-window caveats remain in the measurement disclosure. Origin evidence and coverage move into named disclosures without removing source, reason, original folder, measurement time, cache, queue, truncation, or limit information.

Alert rows use a compact title/subject/date hierarchy and semantic SF Symbols. The repeated row warning moves into one visible list explanation; the selected inspector retains the full limitation beside evidence and coverage. Preferences, process/Docker review, episode acknowledgment, and both one-hour and twenty-four-hour snoozes remain available. Preferences persistence behavior is unchanged. The obsolete DockerView implementation is removed for US004 integration.

`native/Tests/ProjectPresentationTests.swift` adds meaningful checks for project search across names, canonical/repository folders and providers; missing measurements remaining distinct from measured zero during sorting; and root/shared/unknown origins remaining distinguishable. No model or store implementation was edited.

## Validation and integration

Static source checks confirmed the exported project inspector, resizable split, removal of the old fixed chooser height, removal of DockerView, and presence of every original alert action. Both owned Swift files were checked for trailing whitespace. Swift compilation, test execution, and live default/minimum-width Light/Dark review are intentionally deferred to the root's single combined integration run, as requested; no build/test success or visual pass is claimed here.

The source depends only on the specified UIFormat pathTitle, compactPath, date and duration helpers plus existing Format, ResourceTable, DetailLine and ResourceStore APIs. Root routing must show ProjectInspectorView when a project is selected without a selected member process, and route Docker to DockerWorkspaceView. The new project tests must be included in the combined Swift suite.

Assumptions: none beyond the approved implementation contract. No destructive action, external write, app launch, or deployment was performed.


## US001 scoped addendum: Storage presentation

`native/Sources/StorageViews.swift` now accepts an `onInspect` callback, defaulting to an empty closure, and invokes it when a nonempty inspected row identity changes. A native Table binds its row selection to inspectedID for mouse and keyboard inspection; separate checkboxes continue to own the batch selection set. Allocated size and coverage have stable comparison columns. The redundant local search field is removed because the shared toolbar owns StorageStore.search; object search and the existing size-order control remain available, and receipt paths also respect the shared query.

ContentUnavailableView distinguishes an unanalysed scope, an active analysis awaiting objects, an empty category, missing query matches, and empty receipt history. Default scope selection is labeled “Ámbitos predeterminados.” Volume summaries show available and total capacity with local measurement times. Real capacity history remains available in a disclosure and explicitly describes unavailable samples rather than synthesizing a line.

One selection-dependent review menu retains generated-file trash, permanent generated-file deletion, worktree retirement, and receipt purge. The menu is disabled without batch choices, and unsupported object selections retain their existing operation eligibility checks. Inspector fields now use human labels, local dates, selectable complete paths, copy/Finder controls, coverage disclosures, visible protection reasons, and a Git disclosure retaining the original checks and their evidence.

The scan, polling, category/receipt reset, review transport, confirmation binding, irreversible acknowledgment reset, plan-expiry gate, execution call, operation cancellation, recovery path, and recovery Finder controls retain their existing behavior. No StorageStore, model, backend, or protocol file was changed. Static checks confirmed all four review operations, callback/selection bindings, removal of the local search field, and preservation of the confirmation/expiry/recovery controls. No Swift compilation, tests, or live visual pass was run; these remain part of the root-owned combined integration check.
