# Verification of Recursos 0.5

## Delivered behavior

Processes show measured origin rather than duplicate generic names. Projects use canonical checkout/worktree identity, disjoint PID/start membership, own measured CPU and explicit RSS/coverage limitations. Alerts distinguish age, observed own low CPU and possible forgotten work; busy or unmeasured descendants block possible-forgotten inference. Docker is read-only, cached, bounded and separate from host accounting. Acknowledgment and one/24-hour snooze persist with configurable thresholds.

## Automated and independent evidence

The final complete Python discovery run passed 78 tests in 18.162 seconds. The final Swift suite passed 33 tests. Evidence copies are in docs/evidence/project-groups-alerts/python-tests.txt and swift-tests.txt. Tests were written red before implementation; specialist reports retain the red/green records. Independent evaluation reproduced and then verified corrections for both snooze bugs, actual concurrent persistence and fresh-interpreter readback. Origin expiry/failure/PID reuse and nonblocking retention were independently verified. Both final judges approved their scoped source/visual gates.

## Actual native verification

The installed release at ~/Applications/Recursos.app is 0.5.0, bundle 6, locally ad-hoc signed. Bundle engine hashes equal canonical source; backup and hashes are in installation.json. Actual CUA controls exercised project/member inspection, exact alert-to-process navigation, stopped-container alert-to-Docker navigation, native settings Save/reload, pause and resume. Full origin, provider/name, PID, age, evidence and confidence were present. Native-controls.json records the exact scope. Real user alerts were not acknowledged/snoozed for testing; those mutations were independently verified against real temporary local persistence.

Actual current-process-window captures cover Light/Dark Projects and Alerts plus Dark Docker. The first full mixed-appearance capture exposed a DEBUG-only propagation defect; those failed images remain under native-final for audit. The corrected sequence in native-verified is coherent and independently approved. The capture override is DEBUG-only, resets to nil/system, restores each window appearance and quits after capture. Installed release follows macOS Dark. No global theme preference was changed.

## Performance

For 1,200 fixture processes, grouping alone had p95 4.934ms. Cached origin selection + grouping + alert bookkeeping with 30 agent roots had p95 44.319ms over 50 runs, below the 50 ms target; maximum 58.238 ms is retained rather than presented as a hard real-time guarantee. No external I/O is included in that bookkeeping measurement.

Alternating three baseline 0.4.1 and three new 0.5.0 read-only snapshots on the live Mac returned 1,233–1,237 processes. Baseline durations were 0.656–0.754seconds; new durations 0.689–0.795seconds. After asynchronous warmup the new collector identified 306–314 process origins across 32 projects, with remaining unknown/budget coverage explicit. Concurrent lightweight CPUReader response p95 was 0.222 ms, maximum 0.247 ms; four requests per second included shared subsecond-cache hits. This is reader latency, not an end-to-end UI or universal benchmark. Initial failed collection evidence is preserved separately; live retry and final alternating probe succeeded.

## Limits

No new hidden inventory timer exists. Visibility behavior is source/test verified; an independent HTTP request counter during hidden windows was not instrumented. Minimum window bounds are recorded, but a complete manual minimum-size visual pass and genuine OS Increase Contrast/accessibility certification are not claimed. The app still depends on local Python and has a local ad-hoc signature, not a notarized standalone distribution. No external release, push, cleanup policy, CPU quota, agent closure or Docker mutation occurred.

Migrations:none. Feature flags:none. Open assumed decisions:none.
