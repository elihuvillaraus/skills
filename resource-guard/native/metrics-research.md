# Native resource metrics feasibility

Verified on 2026-10-25, using read-only commands under the current non-root account. No implementation files were changed.

## Actual hardware and CPU topology

The machine reports `hw.model=Mac17,9`, Apple M5 Pro, 18 physical and logical CPU cores, and `hw.nperflevels=2`. Its performance levels are `hw.perflevel0.name=Super`, with 6 physical/logical cores, and `hw.perflevel1.name=Performance`, with 12 physical/logical cores. The GPU reports 20 cores through the `gpu-core-count` IORegistry property.

Read the performance-level count, names and counts dynamically through `sysctlbyname`; do not assume that Apple Silicon always has Performance and Efficiency tiers. Apple's topology documentation explicitly says lower performance-level indices identify higher-performance types. These counts do not themselves establish which CPU index in a Mach load array belongs to which tier. Avoid assigning per-core tier labels or calculating tier utilization from an assumed contiguous ordering without a separately verified mapping. The safe first implementation can show the named hardware tier counts and an independently numbered per-core usage graph.

## Per-core CPU utilization

`host_processor_info(mach_host_self(), PROCESSOR_CPU_LOAD_INFO, ...)` succeeded without elevation: return code 0, 18 processors, 72 integer values. Each processor has four cumulative counters in `CPU_STATE_USER`, `CPU_STATE_SYSTEM`, `CPU_STATE_IDLE`, `CPU_STATE_NICE` order. The first observed tuple was `[19714172, 12736957, 70726914, 0]`. The returned allocation was successfully freed with `vm_deallocate` using the integer count multiplied by `MemoryLayout<integer_t>.size`.

Retain a previous sample; compute unsigned counter deltas and `100 * (user + system + nice) / total`. The first sample establishes a baseline and must not appear as a measured interval. Handle zero total deltas and changes in processor count without division errors; clear the baseline when topology changes. Each per-core percentage is normalized to that core. The machine-wide percentage uses the sum of busy deltas divided by the sum of all deltas. No process-to-core attribution is supplied by this API.

## GPU utilization

`ioreg -a -r -c AGXAccelerator` returned an `AGXAcceleratorG17X` service without root permission. Its `PerformanceStatistics` dictionary exposed numeric `Device Utilization %`, `Renderer Utilization %`, and `Tiler Utilization %` values. A sample returned 35, 35, and 17 respectively; another earlier read returned zero. Thus zero is a valid measured value and must be distinct from an unavailable value.

For native integration, the smallest approach is public IOKit service enumeration followed by `IORegistryEntryCreateCFProperty` for `PerformanceStatistics`, plus optional `model` and `gpu-core-count`. Release iterator/service objects. The IOKit property-reading API is public, but these driver-specific utilization property names are not an Apple-documented stable statistics contract. Treat them as optional, validate numeric types and range, and show unavailable if absent. Prefer the device utilization field as the overall value. Do not sum tiler and renderer percentages; they can overlap. Do not label global GPU utilization as utilization of an individual process or GPU core.

The registry also contains `AGXDeviceUserClient` children with PID strings and `AppUsage` accumulated-time entries. Their accounting and aggregation semantics are not established here. They must not be used to invent per-process GPU percentages. GPU core count alone does not provide per-GPU-core activity.

## Power and frequency permissions

`/usr/bin/powermetrics -n 1 -i 100 --samplers cpu_power,gpu_power` failed immediately with the exact message `powermetrics must be invoked as the superuser`. Do not use sudo, install a privileged helper, or prompt for elevation as part of routine sampling. CPU/GPU watts, frequencies and power-domain details should be unavailable unless a separately authorized supported measurement path exists. Do not infer watts from utilization.

## Primary sources

- [Apple: Determining system capabilities](https://developer.apple.com/documentation/kernel/1387446-sysctlbyname/determining_system_capabilities): performance-level enumeration and CPU counts.
- [Apple: host_processor_info](https://developer.apple.com/documentation/kernel/1502854-host_processor_info): public Mach API.
- [Apple XNU: host.c](https://github.com/apple-oss-distributions/xnu/blob/main/osfmk/kern/host.c): host processor-info implementation.
- [Apple: IORegistryEntryCreateCFProperty](https://developer.apple.com/documentation/iokit/1514293-ioregistryentrycreatecfproperty): public registry property-reading API. This establishes the API, not a stable contract for AGX performance dictionary keys.

The runtime permission and metric availability claims above are direct observations from this machine, rather than guarantees for all macOS hardware or sandbox configurations.
