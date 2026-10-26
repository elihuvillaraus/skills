# Source provenance and incident boundaries

## Independent implementation

The approved review studied Stats v3.0.23 at commit `5cf09a8cb0561ff24c28be4e5374d579d0601818`. Stats informed concepts including kernel memory pressure, memory categories and compact native monitoring presentation. Recursos independently implements the approved contract using its existing Python engine and SwiftUI/AppKit/Charts application. No Stats source snippets, Charts.swift implementation, runtime dependency or license artifact were copied or imported in this wave. This is concept research and independent implementation, not a Stats fork. Any later source reuse requires its own pinned file provenance and applicable copyright/license notices.

The existing Python 3 and standard-library engine remains local. The app bundle still requires Python installed on this Mac; this work does not turn it into a self-contained or notarized distribution.

## Evidence boundaries

The final recorded Python log `/tmp/recursos-semantic-python-verified.log` reports 44 tests in 85.809 seconds, OK. The final recorded Swift log `/tmp/recursos-semantic-swift-final.log` reports 20 tests with zero failures. These results supersede pending-suite status, but do not erase intermediate failures documented in backend-report.md. Corrected native contrast rendering, remaining actual control interactions, evaluator approval and installation are separate gates. No documentation statement should be read as approval of a later unverified build.

The bounded cold/warm snapshot comparison is recorded in overhead.json with source hashes, isolated temporary state and 45-second deadlines per call. Installed 0.3 returned sixteen rows in 9.079/8.943 wall seconds and 4.642/4.634 Python CPU seconds. The canonical engine returned 1,871/1,870 rows in 3.008/2.378 wall seconds and 0.440/0.436 Python CPU seconds. Sequential live workloads differ and Python process CPU excludes external helpers; these observations are not universal performance thresholds.

## Session closure investigation

The reported session closures predate this implementation and were not caused by this run. No real user session was stopped, restarted or reprioritized by the implementation or its read-only measurements. The investigated session-end hook has a one-second shutdown-cleanup window. That fact alone does not establish that the hook caused the reported closures. The inspected Jetsam report names postersyncd as killed, not Claude. No causal link between the reported session closures, the hook, and memory pressure has been confirmed. Preserve those boundaries when reporting the incident; do not convert a cancellation message or process disappearance into an established cause.
