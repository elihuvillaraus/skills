# Project grouping and evidence-based resource alerts

Status: Requested and saved before compact. Implementation has not started.

## User objective
Group agent sessions by project so the owner can see the resource cost of an entire project. Add alerts about old or inactive sessions, potentially forgotten processes, and Docker workloads that may no longer be needed. Continue implementation after the requested compact, using the existing orchestrator workflow. Preserve native macOS appearance, especially Dark, and all installed Recursos capabilities.

## Project grouping
Use the project identity already collected for sessions and add a clear project summary with sessions/providers, CPU, equivalent cores, resident memory and associated child workloads. Keep drill-down to session, process, observation window and selected actions. Do not merge unrelated projects merely because their folder names match; decide canonical repository/worktree identity in the specification. Unknown ownership must remain visible as unknown rather than guessed.

Resource aggregation must use disjoint ownership: each live PID/start identity contributes own measured CPU once. Do not sum overlapping session trees, nested independent agents, or a shared service multiple times. Explain missing coverage and unlike measurement windows. Summed RSS is resident memory that can share pages, not exclusive physical RAM. Shared or uncertain services need a separate group or an explicitly documented attribution policy.

## Alerts
Distinguish session age from observed inactivity and from a supported conclusion of abandonment. A quiet terminal, a listening server, PPID 1, or zero recent CPU can all be legitimate. Each alert must state the evidence, measurement time/window, observation coverage, confidence and suggested review action. Use language such as possible forgotten workload where the evidence does not establish abandonment. Allow acknowledgment/snooze and configurable thresholds rather than repeated noisy alerts.

Do not infer hours of inactivity across sleep, monitor restarts or gaps without observations. The current background stream measures only global CPU; heavy session inventory is visibility gated. Background per-session alerts therefore require fresh bounded observations and a measured overhead budget, not the reuse of an old hidden-window snapshot or an all-process shell scan every two seconds.

## Docker
Inventory Docker capabilities and daemon availability after compact. Where available, use read-only container status, stats, age and Compose labels/project metadata to explain likely ownership. Stopped containers, dangling images or a quiet running database are distinct findings; none by itself authorizes deletion or establishes that a workload is unused. Do not attribute all Docker VM cost to one project without evidence. Host VM CPU and container CPU/memory have different accounting domains and must not be added together as though they were disjoint host measurements.

## Authorized boundary
The user requested grouping and alerts, not automatic session termination or Docker cleanup. Do not run prune, delete images/volumes, stop containers, restart agents, or impose new quotas merely to implement alerts. Existing actions remain selected, previewed and identity checked. Any future automatic protection rule needs an explicit budget, duration, targets and allowed response.

## Resume workflow
Read the current checkpoint and Engram context, then use orchestrator and codebase-memory discovery first. Inspect existing project/cwd, agent-tree, coverage and optimization contracts before designing new collection. Write an ASCII layout and self-contained HTML review before native UI implementation. Produce a PRD/specification and independent gates with clear attribution/alert tests. Keep the installed 0.4.1 live CPU, Dark, visible-window refresh and existing safeguards intact. No implementation or validation of this wave is claimed by this brief.
