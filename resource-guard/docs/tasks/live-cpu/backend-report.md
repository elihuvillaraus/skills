# Live CPU backend fix

The host CPU baseline previously advanced only when a heavy system snapshot was requested. After a long period without foreground polling, the next reading averaged the entire gap and could represent approximately nine hours rather than current load.

The backend now exposes authenticated `GET /api/cpu`. Its response contains only `cpu_percent` and the existing `cpu_breakdown` fields. Each server owns a separate CPU reader, baseline, and lock. The endpoint reads Mach host counters directly; it does not acquire the snapshot cache lock or call process inventory, port discovery, memory, IORegistry, or shell commands. Authentication uses the same Host, Origin, and token validation as `/api/state`, before sampling counters.

The initial observation has no percentage. A subsequent valid two-second observation reports its exact interval. Gaps greater than 24 seconds produce an unavailable reading and establish a fresh baseline. Counter failure, nonpositive time, unchanged counters, and reset-like unsigned deltas invalidate the interval. Failure, nonpositive time, zero delta, and counter resets clear the baseline. Genuine 32-bit counter wrap remains supported. The same interval validation now applies to the existing `system_metrics()` host CPU path. Server startup and shutdown behavior remain unchanged.

Validation began with two failing regression tests for the missing independent reader. The focused tests passed after implementation. The complete Python suite passed once: 47 tests in 13.510 seconds. Coverage includes two-second windows, long gaps, zero delta, failure, counter reset, unsigned wrap, nonpositive time, exact endpoint response keys, an initially unavailable endpoint sample, and rejection of missing-token and cross-origin requests. Existing queue, libproc attribution, and action protection tests remain passing. No Vitest, production restart, user process signal, or commit was performed.

The snapshot and live CPU paths use the shared `sample_cpu()` calculation; snapshot collection and startup remain the two existing `system_metrics()` call sites. Native polling integration is owned separately.

## Shared-client minimum window

The live reader now enforces a minimum one-second interval between counter observations. Requests received less than one second after the cached observation return that exact observation, retaining its original `measured_at`, interval, and percentage. They do not read counters or advance the baseline. This also applies during warm-up: multiple clients receive the same unavailable first observation, allowing the next normal two-second request to establish a valid two-second delta. A request at exactly one second may sample again. Negative clock movement bypasses the cache and follows the existing invalid-interval reset policy. The response schema is unchanged.

A regression first reproduced the former subsecond baseline advancement. Four focused live CPU tests then passed, including eight concurrent requests producing one counter observation and interleaved clients preserving two-second windows. After this change, the complete Python suite passed once: 49 tests in 14.275 seconds. No server restart or real user process signal was performed.
