# Independent evaluation

Status: SOURCE_EVALUATION_APPROVED (scoped). Both independently reproduced suppression failures were corrected and passed the same independent probes. Full approval remains pending native interaction and coordinator performance evidence. This is a source and targeted integration assessment; native visual interaction and performance gates remain owned by the coordinator and cannot be inferred from this report.

## Observed passes

- [x] Source aggregation deduplicates original PID/start records and does not sum tree CPU. An independent fixture exercised duplicate records in known, unknown, and shared buckets and observed 300% own CPU, 15 bytes summed RSS, and two identities for every case.
- [x] Independent fake-clock verification excluded a busy descendant from possible-forgotten classification while retaining the factual low-CPU hint.
- [x] Independent fake-clock verification hid and reopened observation within 24 seconds and observed no credited first crossing interval.
- [x] Twenty concurrent mixed settings and snooze writes completed against a real temporary directory. A fresh Python interpreter loaded exactly the final persisted record, including the suppression. The file mode was 0600. No user state was used.
- [x] Source authentication precedes POST body parsing; both preference routes retain Host, Origin, token and 4096-byte request constraints. Settings validation excludes booleans, nonfinite numbers, unsupported versions and unknown fields. Atomic replacement publishes no new preferences before success.
- [x] Source Docker commands use bounded incremental output and timeouts, sanitized Docker connection overrides and an explicit pinned local Unix endpoint. Workload inspect selects only required fields and Compose labels. Container stats do not enter host project totals.
- [x] Source native detail selection uses PID/start query parameters and a request generation guard. Project switching clears member selection. Alert navigation resolves the current identity. Visibility, miniaturization, pause and wake update observation epochs; global CPU retains its independent route.
- [x] Independent live read-only origin collection produced 181 known cache entries in 0.344 seconds after the worker completed. A separate three-process lsof/ps check returned parseable NUL paths and matching targeted identities. This does not replace the coordinator's repeated snapshot/performance gate.

## Corrected reproducible failures

### Docker snooze does not expire

Create a ready Docker inventory at epoch 10000 with one running container, CPU zero, and stats_measured_at 10000. Evaluate it and persist a snooze for that exact alert/episode until 10001. Update both inventory measured_at and stats_measured_at to 10010 and evaluate at 10010. The result is an empty alert list despite fresh qualifying evidence after expiry.

The cutoff map contains only process identities. Docker subject lookup defaults to zero, so the condition comparing evidence end to the snooze expiry remains true indefinitely. Use the applicable Docker evidence timestamp for the expiry freshness check.

### Active snooze is bypassed by a new observation episode

Establish a possible_forgotten alert using low intervals 100–108 and 108–116 after the initial baseline at 100. Persist its snooze until 10000. Change the observation epoch at 120 and then submit low intervals 120–128 and 128–136. The possible_forgotten alert returns at 136 despite the active snooze.

Suppression currently matches the tuple of alert ID and episode for both modes. The specification limits acknowledgment to the same episode but requires snooze to suppress until expiry. An active snooze must continue to apply when the same alert ID receives a new episode.

## Outstanding gates

- [x] The same independent temporary-state probes now pass: expired Docker snooze returns one fresh alert; active process snooze remains suppressed across an observation epoch change.
- [x] An independent ready-inventory fixture produced three distinct findings for an old stopped container, a quiet running service, and a dangling image. Acknowledgment removed exactly one finding and the real persisted preferences contained its ID.
- [ ] Append coordinator evidence for native Projects, member drilldown, unknown origin, Alerts, settings reload, Docker unavailable, Dark, minimum window size and keyboard interaction.
- [ ] Append coordinator evidence for real snapshot attribution, bookkeeping p95, independent CPU timing under stalled workers and hidden-window inventory count.

The owners' Python and Swift suites are separate evidence. This evaluator did not duplicate their complete runs. No process actions, installation, deployment, push or user preferences were mutated.

## Narrow origin refresh recheck

The coordinator's native E2E run found that 60-second cache expiry temporarily erased known projects while refresh was pending. The specification now permits explicitly labeled previous evidence for the same live PID/start up to 120 seconds. Independent boundary probes at evidence ages 59.999, 60, 120 and 120.001 seconds passed. Retained records keep their original observed_at, display the pending-refresh explanation, and add the same project limitation. The source does not mutate the previous origin object. A completed failed refresh becomes unknown; reused PID/start evidence is rejected. Calls remained below 50 ms while the single mocked worker was stalled.

Narrow verdict: SOURCE_EVALUATION_APPROVED for the bounded stale-while-revalidate correction. Native and performance evidence remain separate outstanding gates.

## Final implementation verdict

EVALUATOR_APPROVED for the implemented project attribution, evidence alerts, local preferences and read-only Docker feature, within the evidence scope below. No independently reproduced correctness blocker remains. This verdict supersedes the earlier pending source-only status; the corrected failure reproductions remain above as audit history.

The evaluator read verification.md, installation.json, both final independent judge reports and native-controls.json, then independently opened the corrected projects-dark, alerts-dark, alerts-light and docker-dark native captures. Projects show canonical identity, own CPU coverage, RSS limitations, a selected member and dated origin. Alerts show distinct executable/PID/folder/actual-age subjects and readable selected evidence, confidence, process navigation, acknowledgment and both snooze controls. Corrected Light and Dark rendering is coherent and legible. Docker shows stopped timestamps, Compose evidence, unavailable stopped-container stats and the explicit separation from host accounting. Its DEBUG capture also contains an unrelated process inspector because CaptureCoordinator deliberately selects the first process for every nonoverview section; that inspector is not treated as Docker-detail evidence. Ordinary section navigation clears that selection.

The coordinator's actual installed native interaction evidence covers project/member inspection, exact alert-to-process identity navigation, stopped-container alert-to-Docker navigation, native settings Save and owner-only file readback, monitor restart/reopened settings, and pause/resume. Acknowledgment and snooze buttons were observed natively; their mutations, expiry and restart behavior were exercised against real temporary persistence in the independent checks above rather than hiding real user alerts. Installation evidence identifies version 0.5.0 build 6 with canonical engine hashes and a verified local ad-hoc signature.

The coordinator records 78 passing Python tests and 33 passing Swift tests. These suites were not redundantly rerun by this evaluator. The final combined cached selection/grouping/alert fixture reports p95 44.319 ms over 50 runs for 1,200 processes and 30 agent roots; its 58.238 ms maximum is not a hard real-time guarantee. Live alternating baseline/new snapshots and an independent lightweight CPU-reader latency measurement are recorded in verification.md. External/filesystem waits are excluded from the pure bookkeeping figure.

Limits remain explicit: no independent hidden-window HTTP request counter was instrumented; unchanged source policy and native visibility tests support that behavior. No complete manual minimum-window-size pass, genuine OS Increase Contrast test or broader accessibility certification is granted by this verdict. The saved standard-size screenshots do not establish those conditions. The app still requires local Python and uses a local ad-hoc signature. This approval does not authorize an external release, push, workload termination, cleanup or Docker mutation.
