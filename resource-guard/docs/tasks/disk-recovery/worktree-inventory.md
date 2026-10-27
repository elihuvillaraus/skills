# Worktree storage inventory

Observed on 2026-10-27T15:08:11.893211. This inventory is read-only. No files, Git registrations, processes, containers, or volumes were removed.

## Findings

The scoped inventory found 376 registered paths across 60 distinct Git common directories. Of these, 304 have linked-worktree .git files, 60 have main or standalone .git directories, and 12 have absent or unknown Git metadata. Ten of the latter directories still exist, so directory existence alone must not be treated as a valid checkout. There are 153 registered paths under .claude/worktrees.

The repositories with most registered paths are baby-copilot (77), sellia (52), ai-content-machine/marcus (38), zeus (30), controlai (24), and atenea (17). These counts include main checkouts and any stale registrations.

A direct metadata check found 462 generated directory candidates: 228 root node_modules, 177 apps/web/node_modules, 42 apps/web/.next, three root .next, two web/.next, five web/node_modules, and five dist directories. These are candidates for inspection, not deletion approvals.

## Measured build output

All 47 discovered non-symlink .next directories were measured: 43.56 GiB in allocated blocks. The largest eight have zero Git-tracked entries, verified with git ls-files. Process cwd observations are point-in-time evidence only.

- 8.72 GiB: `/Users/elihuvillaraus/Docs/SaaS/speechlytics/apps/web/.next`. Observed worktree process PIDs: 724, 821, 1125, 1147, 1148, 2308, 2310, 3505, 3664, 14251, 14497, 28810, 29015, 35303, 35440, 35755, 64553, 65006, 65773, 65873, 66217, 71834, 73115, 73292, 96730, 96835.
- 5.12 GiB: `/Users/elihuvillaraus/Docs/SaaS/speechlytics-integracion/apps/web/.next`. Observed worktree process PIDs: 16457, 16506, 22659, 22710, 36887, 37016.
- 3.87 GiB: `/Users/elihuvillaraus/Docs/SaaS/iris-branding/apps/web/.next`. No process cwd observed in that checkout.
- 3.64 GiB: `/Users/elihuvillaraus/Docs/SaaS/midas/.next`. Observed worktree process PIDs: 60448, 60452, 87342, 87612, 87919, 90931, 90933, 90934.
- 3.43 GiB: `/Users/elihuvillaraus/Docs/SaaS/atenea/.claude/worktrees/mlops-implementation/apps/web/.next`. No process cwd observed in that checkout.
- 1.70 GiB: `/Users/elihuvillaraus/Docs/SaaS/iris-baseline/apps/web/.next`. No process cwd observed in that checkout.
- 1.69 GiB: `/Users/elihuvillaraus/Docs/SaaS/atenea-cockpit-ux/apps/web/.next`. No process cwd observed in that checkout.
- 1.46 GiB: `/Users/elihuvillaraus/Docs/SaaS/atenea-demo-world/apps/web/.next`. No process cwd observed in that checkout.
- 1.18 GiB: `/Users/elihuvillaraus/Docs/SaaS/iris-pr84/apps/web/.next`. Process association is recorded per worktree in the JSON.
- 0.86 GiB: `/Users/elihuvillaraus/Docs/SaaS/atenea-credenciales/apps/web/.next`. Process association is recorded per worktree in the JSON.
- 0.84 GiB: `/Users/elihuvillaraus/Docs/SaaS/iris-home/apps/web/.next`. Process association is recorded per worktree in the JSON.
- 0.71 GiB: `/Users/elihuvillaraus/Docs/SaaS/iris-home-us008/apps/web/.next`. Process association is recorded per worktree in the JSON.
- 0.65 GiB: `/Users/elihuvillaraus/Docs/SaaS/iris-home-us009/apps/web/.next`. Process association is recorded per worktree in the JSON.
- 0.61 GiB: `/Users/elihuvillaraus/Docs/SaaS/fitai/.claude/worktrees/exercise-library/web/.next`. Process association is recorded per worktree in the JSON.
- 0.51 GiB: `/Users/elihuvillaraus/Docs/SaaS/iris-home-us010/apps/web/.next`. Process association is recorded per worktree in the JSON.

## Measured dependencies

A 30-second bounded scan completed 34 dependency directories before its own du subprocess was terminated. These completed results total 19.94 GiB. This is partial coverage; it is not the dependency total.

- 5.18 GiB: `/Users/elihuvillaraus/Docs/SaaS/pdg/node_modules`.
- 0.94 GiB: `/Users/elihuvillaraus/Docs/SaaS/atenea-credenciales/node_modules`.
- 0.94 GiB: `/Users/elihuvillaraus/Docs/SaaS/atenea-demo-world/node_modules`.
- 0.94 GiB: `/Users/elihuvillaraus/Docs/SaaS/atenea-cockpit-ux/node_modules`.
- 0.94 GiB: `/Users/elihuvillaraus/Docs/SaaS/atenea-demo/node_modules`.
- 0.94 GiB: `/Users/elihuvillaraus/Docs/SaaS/atenea-integration/node_modules`.
- 0.94 GiB: `/Users/elihuvillaraus/Docs/SaaS/atenea-origins/node_modules`.
- 0.94 GiB: `/Users/elihuvillaraus/Docs/SaaS/atenea-superadmin/node_modules`.
- 0.94 GiB: `/Users/elihuvillaraus/Docs/SaaS/atenea-ventas/node_modules`.
- 0.93 GiB: `/Users/elihuvillaraus/Docs/SaaS/atenea/.claude/worktrees/claro-flows-operational/node_modules`.

## Protected work and unknown states

The active main checkouts inspected were dirty. In particular, fitai had 63 tracked changes and 685 untracked entries, midas had two and 231, sellia had 405 and 134, speechlytics had six and 50, and baby-copilot had 20 and 74. Local upstream comparisons showed fitai ahead by 59 commits, midas by 42, speechlytics by 36, baby-copilot by one, and FCS-Lily by 11. No fetch was performed, so these comparisons use local tracking refs. Untracked entries can represent collapsed directories rather than individual files. Whole-checkout deletion is not justified.

Three baby-copilot worktrees were locked to Claude PID 14762: agent-a5c11074d29a940bd, agent-aa26438f6fcb9cff7, and agent-abd7a6787eccb065b. The lock metadata is preserved in JSON. Other worktrees retain unknown dirty/untracked/upstream states unless explicitly inspected.

The .codex/worktrees directory exists and was empty. The .orca directory contained keybindings.json and agent-hooks; no worktree directory was found at the tested .orca/worktrees or .local/share/orca locations. Sibling and mar-*-worktrees checkouts are inventoried through Git registrations; their creator is not inferred from names.

## Measurement limits

The initial top-level du scan was stopped after more than 90 seconds without output. Ten-second scans of the large baby-copilot, fitai, and Marcus .claude/worktrees parents also timed out. The sellia .claude/worktrees parent measured zero allocated blocks. These failures must not be interpreted as zero storage.

du -k reports allocated filesystem blocks, while logical byte lengths can differ for sparse files. APFS clones and snapshots can share physical extents, so summing reported blocks does not establish reclaimable space. Hard links may also affect totals; one du invocation deduplicates encountered linked inodes. No exact physical reclaim estimate is claimed.

Build outputs are generally regenerable, but removal can disrupt running servers and the next build requires disk headroom. Dependency directories can require downloads and may contain local modifications. Inspect concrete paths and running processes before authorizing removal. Git metadata, source, untracked work, .env files, and whole worktrees require separate preservation review.

The accompanying JSON contains every registered path, locks, local status evidence, process cwd associations, completed size measurements, and incomplete scan markers.

## Inactive-checkout cache subdirectories

These five checkout paths had no user process cwd observed at the time of the inventory, and their enclosing .next directories had no Git-tracked entries. This does not prove no open files or pending work. The smaller cache subdirectories were separately measured:

- 0.00 GiB: `/Users/elihuvillaraus/Docs/SaaS/iris-branding/apps/web/.next/cache`.
- 0.00 GiB: `/Users/elihuvillaraus/Docs/SaaS/atenea/.claude/worktrees/mlops-implementation/apps/web/.next/cache`.
- 0.00 GiB: `/Users/elihuvillaraus/Docs/SaaS/iris-baseline/apps/web/.next/cache`.
