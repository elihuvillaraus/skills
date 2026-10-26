# Live CPU design review

The written design contract is approved for implementation. The independent lightweight CPU reader, visibility-gated heavy snapshots, unavailable initial reading, explicit pause state, fixed recent chart window, and system appearance default address the reported freshness defect without adding workload controls.

The HTML review artifact has two concrete discrepancies that must not carry into the native implementation:

- The GPU graph lacks visible percentage axis labels, a time window, and time labels. It must display a fixed 0–100% scale and identify its own snapshot sampling window.
- The HTML omits the family breakdown, complete process section, and load-management action. The ASCII layout preserves these, and the native implementation must preserve every existing section, action, and attribution.

## Verification checklist

- A valid sample appears as current only when its timestamp is finite, nonnegative, and no later than the accepted clock tolerance. Negative, nonfinite, and materially future timestamps must never keep a reading fresh indefinitely.
- History rejects invalid timestamps and values. Old samples expire against real elapsed time; future samples cannot stretch or shift the two-minute window. Missing samples produce visible gaps rather than connected lines.
- Pausing stops automatic lightweight and heavy requests. The menu explicitly says paused. Resuming does not present a retained pre-pause value as a new live reading; an unavailable or expired sample remains unavailable until a valid new observation arrives.
- Startup, server failure, long sleep, authentication failure, and intervals greater than 24 seconds produce unavailable readings. The next valid interval restores live state.
- CPU and heavy snapshot requests cannot block each other. Background operation continues lightweight sampling while process inventory remains visibility gated.
- Overlapping requests cannot let an older response replace a newer observation. The implementation must either avoid overlapping CPU requests or reject responses that precede the latest accepted observation.
- Two authenticated clients polling concurrently must not make native CPU availability collapse through repeated zero or extremely short intervals. Verify the endpoint's shared baseline behavior with simultaneous and staggered clients, including one client polling substantially faster than the native two-second cadence. A failed or unavailable response must never be displayed as a current retained percentage.
- CPU and GPU use fixed 0–100% axes with visible units and time labels. Snapshot-derived GPU data remains identified separately from live CPU data.
- Memory pressure remains textual and distinct from CPU state. Stable category colors do not acquire warning semantics accidentally.
- Verify native Dark appearance using the actual system default. No capture-only appearance override may remain in the running review app.

This review inspected the brief, ASCII layout, HTML review artifact, and backend report. It did not inspect implementation source, run tests, build the application, or operate processes. The reported 47 passing backend tests are supporting evidence from the backend report, not an independently repeated result. Existing broader native accessibility gates remain separate.
