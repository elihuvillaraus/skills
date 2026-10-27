# Docker implementation report

Status: RALPH_READY_FOR_EVAL.

Implemented `scripts/resource_docker.py` and focused regressions in `scripts/test_resource_docker.py`. The snapshot API returns copied cached records immediately, starts at most one daemon worker, refreshes only when requested, and retains successful data as stale on refresh failure. No polling loop or mutation command is present.

The worker resolves Docker environment/context precedence before collecting workloads, rejects non-local endpoints, pins workload commands with explicit `--host`, and removes `DOCKER_*` environment overrides. Context metadata honors an explicit Docker configuration directory through a CLI argument. Inspect output requests only the permitted fields and Compose labels. Container statistics remain in the container accounting domain. Inventory and image IDs are bounded independently at 64.

The dedicated subprocess runner incrementally reads stdout and stderr, enforces 1 MiB and 64 KiB bounds, terminates and reaps its own child on overflow or deadline, and never returns raw stderr. Each command receives at most three seconds within a ten-second refresh deadline. Error reasons are fixed strings without endpoint credentials.

Validation used Python unittest only. The red run failed with `ModuleNotFoundError: No module named 'resource_docker'` before implementation. The green run passed all 10 focused tests covering absent CLI, remote overrides, context precedence and pinning, sanitized environment, filtered inspect and comma-containing labels, bounded IDs, worker uniqueness and absence of self-polling, retained stale data, streaming overflow, timeout, and aggregate deadline. Command: `python3 -B -m unittest discover -s /Users/elihuvillaraus/.agents/skills/resource-guard/scripts -p test_resource_docker.py -v`.

Integration API: `docker_inventory_cached(now)`; optional `configure(project_resolver=...)` accepts a cache-only project resolver returning canonical identity metadata. No resolver leaves Compose ownership explicitly unverified. Filesystem project resolution must remain in the independent bounded origin worker. Backend and native agents were notified; the application bundle must include this module.

Migrations: none. Feature flags: none. Full backend and native validation remains owned by the integration agents.
