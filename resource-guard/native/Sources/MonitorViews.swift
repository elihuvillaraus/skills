import SwiftUI

struct CapacityPresentation {
    let title: String
    let reasons: [String]
    let measuredAt: Date?
    let symbol: String

    static func make(record: CapacityRecord?, now: Double, paused: Bool, failed: Bool) -> CapacityPresentation {
        guard let record else { return unavailable(reasons: []) }
        let age = now - record.measured_at
        let fresh = record.version == 1 && record.measured_at.isFinite && record.measured_at > 0 && age >= 0 && age < 24
        let consistent = (record.decision == "allow" && record.can_start) ||
            (record.decision == "defer" && !record.can_start) ||
            (record.decision == "unknown" && !record.can_start)
        guard fresh, consistent, !paused, !failed else { return unavailable(reasons: record.reasons, measuredAt: record.measured_at) }
        switch record.decision {
        case "allow":
            return CapacityPresentation(title: "Capacidad para otra tarea", reasons: record.reasons, measuredAt: Date(timeIntervalSince1970: record.measured_at), symbol: "checkmark.circle")
        case "defer":
            return CapacityPresentation(title: "Posponer trabajo pesado", reasons: record.reasons, measuredAt: Date(timeIntervalSince1970: record.measured_at), symbol: "pause.circle")
        default:
            return unavailable(reasons: record.reasons, measuredAt: record.measured_at)
        }
    }

    private static func unavailable(reasons: [String], measuredAt: Double? = nil) -> CapacityPresentation {
        CapacityPresentation(title: "Capacidad sin lectura", reasons: reasons, measuredAt: measuredAt.flatMap { $0.isFinite && $0 > 0 ? Date(timeIntervalSince1970: $0) : nil }, symbol: "questionmark.circle")
    }
}

struct CoreActivityBar: Identifiable {
    let index: Int
    let value: Double?
    var id: Int { index }
}

enum CoreActivityPresentation {
    static func bars(system: SystemState, now: Double, paused: Bool, failed: Bool) -> [CoreActivityBar] {
        guard let values = system.per_core else { return [] }
        let measurement = system.per_core_measurement
        let fresh = measurement.map { item in
            let age = now - (item.measured_at ?? .nan)
            guard item.status == "ok", age >= 0, age < 24,
                  let start = item.interval_start, start.isFinite,
                  let end = item.interval_end, end.isFinite, end >= start,
                  let duration = item.duration_seconds, duration.isFinite, (1...24).contains(duration),
                  abs(end - start - duration) < 0.1,
                  let timestamp = item.measured_at, timestamp.isFinite, timestamp >= end, timestamp - end <= 1 else { return false }
            return true
        } ?? false
        return values.enumerated().map { index, value in
            let usable = !paused && !failed && fresh && value.map { $0.isFinite && (0...100).contains($0) } == true
            return CoreActivityBar(index: index, value: usable ? value : nil)
        }
    }
}

struct MonitorDashboardView: View {
    @EnvironmentObject private var store: ResourceStore
    let snapshot: Snapshot

    private var system: SystemState { store.displaySystem ?? snapshot.system }
    private var capacity: CapacityPresentation {
        CapacityPresentation.make(record: snapshot.capacity, now: store.now.timeIntervalSince1970, paused: store.paused, failed: store.error != nil)
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            HStack(alignment: .top, spacing: 10) {
                Label(capacity.title, systemImage: capacity.symbol)
                    .font(.system(size: 13, weight: .semibold))
                    .accessibilityLabel(capacity.title)
                Spacer(minLength: 4)
                Button("Revisar acciones…") { store.showOptimization = true }.disabled(store.actionRunning)
            }
            Text("Asesoría cooperativa; no reserva capacidad." + (capacity.measuredAt.map { " Observada " + $0.formatted(date: .omitted, time: .standard) + "." } ?? ""))
                .font(.system(size: 11)).foregroundStyle(.secondary)
            if !capacity.reasons.isEmpty {
                Text(capacity.reasons.joined(separator: " · ")).font(.system(size: 11)).foregroundStyle(.secondary).textSelection(.enabled)
            }

            HStack(alignment: .top, spacing: 15) {
                compactMetric("CPU", store.currentCPU.map(Format.percent) ?? "—", detail: "equipo")
                compactMetric(system.memory == nil ? "RAM ocupada" : "RAM en uso", system.memory?.used_bytes.map(Format.memory) ?? (system.memory == nil ? Format.memory(system.used_bytes) : "—"), detail: system.memory == nil ? "incluye caché" : "sin caché reutilizable")
                compactMetric("Swap", system.memory?.swap_bytes.map(Format.memory) ?? Format.memory(system.swap_bytes), detail: "usado")
                compactMetric("Carga 1/5/15", system.load.prefix(3).map { Format.number($0) }.joined(separator: " / "), detail: "\(system.cores) núcleos")
            }

            CPUSplitView(cpu: system.cpu_breakdown)
            HStack(alignment: .top, spacing: 14) {
                UsageHistoryChart(title: "CPU", value: store.currentCPU.map(Format.percent) ?? "—", samples: store.history, now: store.now, compact: true)
                UsageHistoryChart(title: "GPU global", value: store.currentGPU.map(Format.percent) ?? "—", samples: store.gpuHistory, now: store.now, tint: .teal, compact: true)
            }
            HStack(alignment: .top, spacing: 16) {
                VStack(alignment: .leading, spacing: 5) {
                    StateLabel(presentation: store.memoryPresentation, compact: true)
                    Text("RAM comprimida \(system.memory?.compressed_bytes.map(Format.memory) ?? Format.memory(system.compressed_bytes)) · swap \(system.memory?.swap_bytes.map(Format.memory) ?? Format.memory(system.swap_bytes))")
                        .font(.system(size: 11)).foregroundStyle(.secondary).lineLimit(1)
                }.frame(maxWidth: .infinity, alignment: .leading)
                CoreActivityView(system: system, compact: true)
            }
            Text("Tabla " + Date(timeIntervalSince1970: snapshot.timestamp).formatted(date: .omitted, time: .standard) + (store.paused ? " · pausa" : store.error != nil || store.now.timeIntervalSince1970 - snapshot.timestamp >= 24 ? " · datos retenidos" : ""))
                .font(.system(size: 11)).foregroundStyle(.secondary)
            DisclosureGroup("Memoria, cobertura y sesiones") {
                VStack(alignment: .leading, spacing: 14) {
                    MemoryConditionView()
                    CPUCoverageView(snapshot: snapshot)
                    MemoryBreakdownView(memory: snapshot.system.memory)
                    MiniHistoryView(title: "Presión de memoria", samples: store.memoryHistory, pressure: true)
                    HStack {
                        CountLine(title: "Agentes", count: snapshot.agents?.count ?? snapshot.claude.count)
                        CountLine(title: "Pruebas", count: store.activeTests)
                        Button("Núcleos y GPU") { store.section = .hardware }.buttonStyle(.link)
                    }
                }.padding(.top, 8)
            }.font(.system(size: 12))
        }
        .padding(.trailing, 6)
    }

    private func compactMetric(_ title: String, _ value: String, detail: String) -> some View {
        VStack(alignment: .leading, spacing: 2) {
            Text(title).font(.system(size: 11)).foregroundStyle(.secondary).lineLimit(1)
            Text(value.isEmpty ? "—" : value).font(.system(size: 14, weight: .medium)).monospacedDigit().lineLimit(1).minimumScaleFactor(0.75)
            Text(detail).font(.system(size: 11)).foregroundStyle(.secondary).lineLimit(1)
        }.frame(maxWidth: .infinity, alignment: .leading)
    }
}
