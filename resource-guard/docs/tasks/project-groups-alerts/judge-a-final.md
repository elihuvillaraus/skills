# Final independent review A

## Verdict

The inspected native transport and identity changes pass source review. Final visual approval is blocked by the Dark evidence described below. This review did not rerun the reported Python or Swift suites.

## Concrete blocker

`docs/evidence/project-groups-alerts/native-final/alerts-dark.png` shows the alert inspector with near-black primary and secondary text against a dark background. The selected alert title, exact subject, origin, age, start, coverage and evidence are consequently difficult to read. The sidebar and main content in that capture remain light. The capture metadata reports `NSAppearanceNameDarkAqua` and `current-process-window`, so the current saved evidence does not establish the required preserved Dark appearance. The Projects and Docker files named `*-dark.png` similarly show predominantly light content.

The smallest sufficient next step is to obtain a coherent actual Dark rendering of the final build and inspect the selected alert evidence. If the discrepancy is limited to the capture appearance override, correct that capture path and replace the evidence. If it also occurs in ordinary Dark operation, correct the appearance propagation before replacement. No broader redesign is required.

## Source and screenshot findings

The canonical delta against `~/Docs/SaaS/skills-repo/resource-guard` adds isolated project, alert and Docker views and models. Project selection filters member records by exact PID/start membership, and changing projects clears the selected member. Member selection reuses the existing process table and inspector. The selected project path is available in full, copyable and revealable through native APIs. The captured Projects screen shows a real project, its member and that member's origin evidence.

Alert cards and the inspector resolve their subject by exact PID/start, show origin and actual age, and preserve the original start string. Missing current identity is represented explicitly. The process-review navigation resolves the same current identity before selecting it. Native requests retain the authenticated transport and independent CPU endpoint. The observation header is limited to state requests. Existing process action controls and confirmation text remain in the source delta.

Unknown and pending/stale origin reasons are rendered by OriginView, and coverage limitations remain visible. The current source evaluation records independent checks of stale-origin boundaries, episode/snooze correction and persistence. These checks are accepted as reported evidence without claiming they were repeated here.

The Docker capture explicitly separates container statistics from host CPU/RSS and shows timestamps and unverified Compose origin. It does not certify that stopped resources can be removed. No new destructive action was found in the inspected native delta.

## Gate boundary

Source correctness approval does not replace the coordinator's interaction, minimum-size, keyboard, performance and persistence evidence. Those remain recorded by their respective owners. Reviewer A's only observed final blocker is the incoherent and unreadable Dark rendering in the supplied final capture.

## Corrected final visual evidence

Independently opened `native-verified/alerts-dark.png`, `projects-dark.png`, `docker-dark.png`, `alerts-light.png` and `projects-light.png`. The Dark captures now render coherent dark sidebar, content and inspector backgrounds with readable primary/secondary text. The alert subject, folder, age, original start and evidence are legible. Light captures remain coherent and readable. The earlier visual blocker is resolved; the obsolete `native-final` captures are superseded by `native-verified` for this gate.

Final scoped verdict: APPROVED. Reviewer A has no remaining concrete blockers in the reviewed source, identity transport or corrected visual evidence. This narrow recheck did not rerun suites or independently certify other owners' performance and interaction evidence.
