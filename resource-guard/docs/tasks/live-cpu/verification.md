# Live CPU / Dark / graph verification

The focused code and design delta passed independent review. The backend passed 49 tests; the native suite passed 26 tests. The new authenticated CPU endpoint was compared over approximately the same two-second interval with an independent host-statistics observation:28.755%direct versus28.759083%API over2.0047seconds, absolute difference0.004percentagepoints. This is a bounded measurement, not a promise of exact equality with sequential Stats readings.

macOS AppleInterfaceStyle was Dark. The unintended live process was the old capture app PID83280 at /tmp/Recursos-semantic-distinct-review.app, whose capture session retained forced Aqua. Its native Quit action was executed and ps confirmed the PID gone. The regular release review and installed0.4.1were verified in native Dark. No global macOS preference was changed. Debug capture now restores each window appearance with defer, and pixel size uses the actual backingScaleFactor instead of assuming2x.

Native actual controls verified keyboard pause/resume: pause retains historical status, and resume shows no current CPU until a new interval begins after resume. Real native charts show fixed0–100axes, a120-second time window and actual gaps. Full process inventory and other sections remain available; memory/coverage details are behind a disclosure. GPU/table timestamps are explicit, and unavailable/stale GPU does not masquerade as current.

Default ~/Applications/Recursos.app was updated to0.4.1after focused code review and tests; ad-hoc signature and bundled-engine hash were verified. The0.3backup is recorded in installation.json. Actual installed app starts and receives live CPU, preserving system Dark. The monitor server alone was restarted; no user agent, shell, browser, VM or simulator was stopped.

The user opened the actual macOS status indicator at approximately12:18. CUA selected the real popover (system dialog), observed current CPU33.1%with timestamp12:18:55and a2.1-second window, two real compact histories, resource counts and enabled native actions. Its screenshot was inspected. Clicking the actual Abrir Recursos button opened the Resumen main window and refreshed its data; this menu/open-main flow passed. No optimization, cancellation or shutdown action was executed.

A final visibility regression was also corrected: an unminimized, actually visible/nonoccluded main panel continues heavy8-second updates even when another app has focus. Hidden/minimized/occluded panels do not trigger heavy inventory from window visibility alone. Pause still blocks automatic reads; forced manual refresh remains allowed. The policy and retained-state presentation use the same visibility predicate. Two red-then-green tests cover this guard.

The broader prior Beta genuine system IncreaseContrast/accessibility certification remains unverified and is separate from this approved CPU/theme/graph fix. No claim of full previous Beta certification is made.
