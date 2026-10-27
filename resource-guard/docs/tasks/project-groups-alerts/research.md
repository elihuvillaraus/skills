# Research: project ownership and evidence alerts

## Confirmed existing behavior

Discovery began with codebase-memory `search_graph` on `Users-elihuvillaraus-.agents-skills-resource-guard` (query `session cwd snapshot`), which returned `Models.Snapshot`; source inspection then established the seams below. No live Docker inventory or performance measurement is claimed by this document.

- `scripts/recursos.py:669 snapshot()` samples all processes, retains own CPU intervals and coverage, and publishes session inventories. Its generic `processes` allowlist drops cwd/project, which explains anonymous node/claude/VM rows even though session enrichment already resolves some roots.
- `cache_working_directories` batches lsof cwd queries with a three-second timeout, caches by PID/start for 60 seconds, and caches failures. `cwd_for` can otherwise execute a per-PID query. Extend the batch path; avoid calling the fallback repeatedly for generic rows.
- `project_name` is a display heuristic around SaaS/Sites or basename. It is unsuitable as a grouping identity: two checkouts can share that name.
- `agent_roots` preserves independently nested agents, while `enrich` sums complete descendant trees. Summing enriched roots would double count nested agents. Group from original own process records instead.
- `ProcessRecord` and `ProcessCoverage` in `native/Sources/Models.swift` already carry PID/start, interval endpoints, own CPU, measurement state and limitations. `ResourceRow` currently chooses tree CPU and a short title; new project totals must not reuse those tree sums.
- `ResourceStore` independently refreshes `/api/cpu` and gates heavy inventory on visibility. `/api/state` caches snapshots for five seconds. Keep global CPU polling independent of attribution/Docker work.
- The HTTP server already authenticates local requests with Host, Origin and `X-Recursos-Token`. Preserve that boundary for settings and acknowledgment writes.
- `native/DESIGN.md` specifies a native sidebar, table and inspector, semantic colors, system typography, independent scrolling and no continuous animations. The review HTML expresses hierarchy; it is not a WebView implementation.

## Smallest approach

Extend the existing Python snapshot and Swift Decodable models. Use standard-library filesystem inspection to locate the nearest `.git` boundary; no subprocess per directory, no dependency and no remote lookup. A worktree remains a separate project, with its common repository optionally displayed as metadata. Use SwiftUI native controls for project list, evidence inspector and settings. Add one asynchronous Docker cache worker isolated from the CPU endpoint.

## Risks requiring implementation evidence

Cwd is origin evidence, not proof of user intent. Processes can change directory; timestamp and source must be visible. Permissions and bounded inventory leave unknown rows. Sparse observations cannot prove inactivity during hidden windows or sleep. Docker permissions, remote contexts and absent CLI are normal states. RSS sums can share pages. Performance budgets and Docker capability remain unverified until the implementation gates run.

## Live capability evidence provided by coordinator

`docker-capabilities.json` records `/usr/local/bin/docker`, available `desktop-linux` daemon and Compose labels including working directories, config files, project and service. A bounded read-only ps plus filtered inspect probe took 0.436 seconds. Running and stopped containers were both present. This is capability evidence, not proof of unused workloads. Inspect must use structured JSON fields; splitting the Labels column at commas corrupts config-file values. The process detail serializer currently removes cwd at line 1034; selected-process detail must retain freshly collected origin evidence.
