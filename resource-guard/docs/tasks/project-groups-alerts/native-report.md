# Native implementation report

## Sprint contract

The native implementation adds Projects, Alerts and read-only Docker sections while preserving every existing sidebar section, the split layout, independent CPU refresh and existing identity-checked process actions. Projects show measured own CPU normalized to equipment capacity, equivalent cores, coverage and summed RSS caveats. Project members use the existing native table and inspector. Unknown and shared ownership remain represented by the supplied project records.

Origin evidence appears below the executable title and in the process inspector. The inspector prefers the freshly loaded selected detail origin. Canonical paths, original working directories, measurement times, evidence sources and reasons are retained. Paths are selectable text; copy and Finder use native APIs and absolute file paths.

Alerts distinguish age from observed low CPU and expose evidence, coverage, confidence and measurement time. The settings form posts through the authenticated local API; acknowledgment and one-hour/twenty-four-hour snooze use the dedicated endpoint and then request a new state snapshot. Errors remain visible in the settings form. Docker review navigates to its read-only inventory, with container-domain statistics separate from host accounting.

Visible, unpaused state requests send a UUID observation epoch. Repeated continuous requests keep the epoch; pause, visibility loss, wake and restart invalidate it. Window occlusion and minimization update the epoch immediately. The CPU endpoint never receives this header. Swift models tolerate absent additive snapshot records and optional evidence fields.

## Assumptions

The backend supplies the specified records, validation and persistence. Native acknowledgment success is followed by a state request, while persistence across engine restart remains an integration test owned by the backend. Native UI controls do not prove backend durability by themselves. Separate backend modules are bundled from the explicit resource_projects.py, resource_alerts.py and resource_docker.py allowlist when those files exist.

## Validation

TDD red: ProjectAlertTests initially failed compilation because OriginEvidence, ProjectRecord and ObservationEpoch did not exist. The final Swift run executed 29 tests with zero failures, including origin reason decoding, null own CPU and stable/reset observation epoch tests. Existing model, semantic, visibility, history and CPU tests also pass. A title change initially broke legacy project search; retaining project metadata in searchable fields corrected the regression.

Command: `nice -n 10 xcrun swift test --package-path native --scratch-path ~/Library/Caches/resource-guard/swift-build --jobs 2`.

Review builds use the same external scratch directory, two jobs and reduced priority. The build metadata is version 0.5.0, bundle 6. Debug capture targets cover Projects in Light and Dark, Alerts in Light and Dark, and Docker in Dark, retaining the original appearance restoration. Independent visual inspection, minimum-size verification and keyboard flow remain external acceptance checks; this report does not assert UI approval.

Migrations: none. Feature flags: none. Assumed decisions: none. No commit, push, installation or launch was performed.

## Evaluator follow-up

The Docker cards now expose original creation/start/finish timestamps and the statistics measurement time. Stopped containers explicitly say that they consume no running CPU and invite retention review. Low CPU on a running container is labeled as one instantaneous sample, without inferring inactivity. Origin coverage is decoded and shown in Projects and Processes with known/unknown counts, queried/cached counts, the identity bound and truncation. Optional queued/pending counts are shown when the backend supplies them.

A second red/green cycle added a regression for canonical and original folder preservation and a known-absolute-path Finder helper. The new test first failed because the helper did not exist. The final v2 Swift suite passed 30 tests with zero failures (`/tmp/recursos-native-v2-tests.log`). The earlier app bundles are preserved; v2 review bundles use unique output paths. Final engine rebundling remains necessary if backend sources change afterward.

## Observed anonymous-alert correction

Native acceptance found that repeated age-only cards did not identify their subjects. Alert cards and the evidence inspector now resolve exact PID/start identities against the current process inventory and display executable/provider, PID, origin folder and actual process age. The inspector also shows origin evidence and the original process start. A missing current identity is explicit rather than silently reusing a process with the same PID. Docker and image cards preserve their subject identifier with full text in the tooltip.

The new pure-helper regression first failed because subjectDescription did not exist; its assertions then passed for canonical project folder, PID, process age and missing-current-identity behavior. The full Swift suite passes 31 tests. Logs: `/tmp/recursos-native-subject-red.log` and `/tmp/recursos-native-subject-tests.log`. No action semantics changed. The coordinator will build the final bundle after backend integration.

## Debug capture appearance correction

Mixed Light-then-Dark capture sequences exposed an inconsistent SwiftUI environment: AppKit window appearance alone updated the inspector while retaining a Light main surface. Debug capture now sets an explicit optional SwiftUI preferred color scheme for each target and restores the override to nil together with the original window appearance at the end of each target. Aqua and high-contrast Aqua map to Light; Dark Aqua and high-contrast Dark Aqua map to Dark. All override state and the view modifier are DEBUG-only. Capture still terminates the review application after all targets and does not alter the global macOS appearance.

The regression test first failed for the absent appearance mapping helper, then passed the Light, Dark, high-contrast Dark and nil/system cases. The Swift suite passed 32 tests with zero failures. Logs are `/tmp/recursos-native-appearance-red.log` and `/tmp/recursos-native-appearance-tests.log`. The unique debug build is `/tmp/Recursos-projects-appearance-review.app`; the production bundle was not rebuilt or changed by this DEBUG-only correction. Native mixed-sequence screenshots remain the final visual verification.

## Preference warning transport

Snapshot now decodes the optional alert_preferences_warning string. Alerts and the native Preferences sheet display that recoverable warning without offering a destructive action. Old snapshots continue decoding with a nil warning. The regression first failed for the missing field and then passed both warning and old-snapshot cases; the final Swift suite passed 33 tests with zero failures. Logs: `/tmp/recursos-native-warning-red.log` and `/tmp/recursos-native-warning-tests.log`. No bundle was rebuilt for this patch; the coordinator owns the final integrated bundle rebuild.
