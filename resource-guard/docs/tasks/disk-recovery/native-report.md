# Native storage implementation report

US002 implements the native Almacenamiento section and the separately compiled Foundation file helper. Existing CPU, process, project, alert, hardware, Docker and simulator sections retain their routes and models. The new storage transport uses ResourceStore's authenticated local request function; views never obtain or persist the server token.

## Sprint assumptions

The backend owns filesystem accounting, activity evidence, durable recovery state and action capabilities. The native app sends only opaque server-issued IDs. Volumes use the agreed volumes/samples/roots envelope; receipt pages use inventory_id. Unsupported recovery returns the backend's concrete error. No production cleanup is authorized by this implementation report.

Storage performs explicit bounded scans, asynchronous cancellation, scan-state polling and complete page retrieval. Search and size ordering operate over loaded objects; loaded versus total counts remain visible. Four category tabs retain unknown allocation as unavailable, partial coverage and permission reasons, exact paths, worktree evidence and independent Docker accounting. Selection starts empty. Trash, permanent receipt purge and non-force worktree removal have separate review actions and display the server-issued exact effects and paths. Permanent operations require an additional unchecked irreversible acknowledgment. Volume sampling runs every thirty seconds only while the storage view and app window are visible. There is no scheduled filesystem walk.

## Validation

The initial StorageTests run failed because StorageStore and StorageObject did not exist. The final full Swift suite passed 45 tests with zero failures. Tests cover unavailable bytes versus zero, every scan state, failed operation evidence, complete two-page aggregation and search, a large regular file with exact path and inspect-only capabilities, empty initial cleanup selection, persistence-warning decoding, exact opaque-ID folder expansion requests, backend fractional and nonfractional ISO timestamps, real history gap segmentation and plan deadlines that reject expired or invalid values. Logs are native-red.log and native-green.log.

The separately compiled RecursosFileHelper reads bounded JSON, rejects unsupported keys/operations and invalid identities, checks a private escrow parent and non-symlink ancestors, looks up native Trash for the source volume before movement, and requires matching device numbers. It revalidates the staged identity immediately before FileManager.trashItem, then returns only the actual native destination and matching device/inode. No JXA, AppleScript, shell deletion or purge exists in this helper.

The disposable fixture proof in helper-roundtrip.json verifies three refusals before movement, successful actual native Trash movement, returned URL and unchanged device/inode, exact original bytes, and restoration by atomic rename from only that returned fixture path into its absent original slot. The restored fixture remains in its private escrow directory. No unrelated Trash item was inspected or changed. A first attempt overlapped linking and was killed before movement; that separate source fixture remains untouched in .recursos-escrow-9sohaoiz. Recovery tests must treat every ambiguous nonzero helper result after a durable trash intent as unknown, regardless of whether a fixture was observed unmoved.

## Build and review

build.py explicitly includes resource_storage.py and the fixed Contents/Helpers/RecursosFileHelper executable, and declares version 0.6.0 build 7. It refuses compilation unless more than two GiB is free. Swift commands ran with two jobs, nice 10, and the existing external build cache after measuring free capacity. The debug capture target includes light and dark Storage views and preserves the previous capture selection, section and pause state.

Native UI screenshots and the independent evaluator remain required. Production Trash must remain disabled until the complete recovery integration and its unknown-outcome/crash tests pass. No app was installed, no commit was made, and no changes were pushed.

## Evaluator corrections

The evaluator identified missing persistence warnings, a missing server-ID folder expansion control, and a history parser that rejected the backend’s fractional-second ISO timestamps. The native implementation now shows backend warnings next to volume history, offers explicit directory expansion only for available server-issued folder scopes, and uses one timestamp parser for history and plan deadlines. History segments break on server discontinuities, unavailable samples, clock reversal, and gaps exceeding ninety seconds. The timestamp regression first failed in native-history-red.log; the final forty-five-test suite passed.

## Final integration corrections

The helper now validates lexical absolute path components without Foundation's standardized-path alias rewriting, which incorrectly rejected descriptor-verified `/private/var` paths. The actual canonical temporary-directory fixture completed native Trash movement and atomic restoration with exact returned identity and bytes; see helper-roundtrip-canonical-temp.json. Non-symlink ancestor and staged identity checks remain in place.

Operation results expose exact recovery paths when supplied by the server and show each volume's available capacity before and after with its signed observed change. This is labeled as an observation affected by other writers and APFS, not promised recovery. Coverage diagnostics and operation results use bounded disclosure scroll regions. The thirty-two-object review sheet scrolls complete effects, paths and blockers while keeping irreversible acknowledgment and confirmation buttons outside the scrolling content.

DEBUG builds accept an explicit `--panel-info <file>` argument for binding native QA to an isolated localhost fixture engine; existing URL/Host/token validation still applies. Release builds always use the canonical panel-info path. This adapter does not add an HTTP path or a product preference.

The actual simulator-log transport fixture uses kind generated with entry_type regular_file. Carpetas now includes this regular-file type independently of generated classification, while retaining Docker records exclusively in Docker. Its exact transport regression verifies visibility in Carpetas and Desarrollo and empty cleanup selection.

## Explicit permanent-generated operation

The reviewed fourth operation, purge_generated, has its own destructive review button and never replaces or retries Trash automatically. An irreversible plan cannot execute unless the user has explicitly checked its acknowledgment. Only purge_generated sends irreversible_acknowledged:true; the existing three operations retain their exact three-field execution payload. Regression tests prove that unchecked acknowledgment sends no request and that each operation keeps its required payload shape. Storage polling follows visible, nonminimized, unoccluded main windows even when another application holds focus. Inspector source labels are human-readable, with raw source codes confined to tooltips.

## Copy corrections verified from native fixture QA

Following actual native review of the isolated fixture plan, known operation effects, action labels, allocation caveats and scan/coverage/operation states now appear in Spanish. The original exact server effect, warning and confirmation remain available in a disclosure; execution still sends the unchanged server-issued confirmation. An active operation's placeholder failed result without a reason is displayed as in progress rather than a final failure. Actual failed reasons remain visible. The Storage sidebar omits the meaningless process-snapshot count of zero. The copy changes compiled successfully; the final native fixture capture is the visual verification gate.

## Final delivery

Recursos0.6.0/build7 is installed with its0.5 backup. All45 Swift tests pass on final source. Actual installed inspector activation and read-only measurement are recorded in native-final-check.md; installation.json records matching bundled engine/helper and native binary hash. Both genuine Light/Dark captures are retained. No global appearance preference was changed. Extended manual theme/state/keyboard certification remains unverified; no missing product feature is inferred from that limit.
