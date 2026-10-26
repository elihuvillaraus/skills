# Resource protection policy — proposal, not enabled

Restarting Recursos restarts only its monitoring interface/backend. It does not terminate agents, reclaim their allocations, purge swap or establish CPU quotas. The fixed monitor now consumes its own lightweight background CPU observations without collecting the complete process inventory in the background.

A separate opt-in protection policy can evaluate sustained load and per-agent budgets, using the agent root plus its live descendants without counting nested independent agents twice. A budget must state its unit: one complete core is100% in process-style accounting; two cores on18logicalcores are approximately11.11% of total capacity. This is a measurement/alert budget, not an OS-enforced CPU quota.

The rule must specify the threshold, observation duration, recovery condition, cooldown, targets and allowed response. Suitable responses are an in-app alert, deferring new managed tests, reducing supported worker concurrency or reducing the priority of explicitly allowed processes. Current priority controls affect the selected PID only; already-existing children keep their own priority. A priority adjustment changes scheduling preference and does not impose a fixed CPU percentage.

A global high-CPU reading is not enough to identify abandoned work or select tasks to terminate. No automatic kill, forced session restart, memory purge or per-agent hard quota has been enabled. A background per-agent policy would require fresh, bounded tree observations as well as the lightweight global CPU stream; an old hidden-window process snapshot must never trigger actions. Existing test-safe FIFO/one-worker controls remain active where used.
