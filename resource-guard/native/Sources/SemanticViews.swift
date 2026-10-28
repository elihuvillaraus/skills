import AppKit
import Charts
import SwiftUI

struct StateLabel: View {
    let presentation: ResourcePresentation
    var compact = false
    var body: some View {
        Label {
            Text(compact ? presentation.label.replacingOccurrences(of: "Actividad observada", with: "Actividad").replacingOccurrences(of: "No disponible", with: "Sin lectura") : presentation.label).foregroundStyle(.primary)
        } icon: {
            Image(systemName: presentation.symbol).foregroundStyle(presentation.color)
        }
            .help(presentation.label + ". " + presentation.reason)
            .accessibilityLabel(presentation.label)
    }
}

struct MemoryConditionView: View {
    @EnvironmentObject var store: ResourceStore
    var body: some View {
        let state = store.memoryPresentation
        HStack(alignment: .top, spacing: 14) {
            Image(systemName: state.symbol).foregroundStyle(state.color).font(.title3)
            VStack(alignment: .leading, spacing: 4) {
                Text(state.label).font(.system(size: 13, weight: .semibold)).foregroundStyle(.primary)
                Text(state.reason).font(.system(size: 12)).foregroundStyle(.secondary)
                if let date = state.observedAt {
                    Text("Presión observada: " + date.formatted(date: .omitted, time: .standard))
                        .font(.system(size: 11)).foregroundStyle(.secondary)
                }
                if let pressure = store.snapshot?.system.memory_pressure, pressure.status != "ok" {
                    Text(pressure.reason ?? "La nueva lectura de presión no está disponible.")
                        .font(.system(size: 11)).foregroundStyle(.secondary)
                }
            }
            Spacer(minLength: 6)
            Button("Revisar acciones…") { store.showOptimization = true }
                .disabled(store.actionRunning)
        }
        .padding(12)
        .background(state.color.opacity(0.07), in: RoundedRectangle(cornerRadius: 9))
        .overlay { RoundedRectangle(cornerRadius: 9).stroke(state.color.opacity(0.3), lineWidth: 1) }
    }
}

struct UsageHistoryChart: View {
    let title: String
    let value: String
    let samples: [CPUSample]
    let now: Date
    var tint: Color = .accentColor
    var pressure = false
    var compact = false
    var caption: String? = nil
    var visible: [CPUSample] { ResourceHistory.recent(samples, now: now) }

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            HStack(alignment: .firstTextBaseline) {
                Text(title).font(.system(size: compact ? 11 : 12, weight: .semibold))
                Spacer()
                if !value.isEmpty { Text(value).font(.system(size: compact ? 12 : 16, weight: .medium)).monospacedDigit() }
            }
            if visible.isEmpty {
                Text("Sin lecturas en los últimos 2 min").font(.system(size: 11)).foregroundStyle(.secondary)
                    .frame(maxWidth: .infinity).frame(height: compact ? 52 : 92)
                    .background(.quaternary.opacity(0.2), in: RoundedRectangle(cornerRadius: 6))
            } else {
                Chart(visible) { point in
                    if !pressure {
                        AreaMark(x: .value("Hora", point.date), y: .value(title, point.value), series: .value("Tramo", point.segment))
                            .foregroundStyle(tint.opacity(0.1))
                    }
                    LineMark(x: .value("Hora", point.date), y: .value(title, point.value), series: .value("Tramo", point.segment))
                        .foregroundStyle(tint).lineStyle(StrokeStyle(lineWidth: 1.7))
                        .interpolationMethod(pressure ? .stepEnd : .linear)
                    if visible.count == 1 { PointMark(x: .value("Hora", point.date), y: .value(title, point.value)).foregroundStyle(tint).symbolSize(18) }
                }
                .chartXScale(domain: now.addingTimeInterval(-120)...now)
                .chartYScale(domain: pressure ? 1...3 : 0...100)
                .chartXAxis {
                    AxisMarks(values: [now.addingTimeInterval(-120), now.addingTimeInterval(-60), now]) {
                        AxisValueLabel(format: .dateTime.hour().minute()).font(.system(size: 10))
                    }
                }
                .chartYAxis {
                    AxisMarks(values: pressure ? [1, 2, 3] : [0, 50, 100]) { value in
                        AxisGridLine().foregroundStyle(.secondary.opacity(0.13))
                        AxisValueLabel {
                            Text(pressure ? ([1: "Normal", 2: "Alta", 3: "Crítica"][value.as(Int.self) ?? 0] ?? "") : "\(value.as(Int.self) ?? 0)%")
                                .font(.system(size: 10))
                        }
                    }
                }
                .frame(height: compact ? 56 : 106)
                .accessibilityLabel(title + ". Historial real de los últimos dos minutos. Los huecos no se unen.")
            }
            if !compact { Text(caption ?? (pressure ? "Presión observada · últimos 2 min" : "0–100% · últimos 2 min")).font(.system(size: 11)).foregroundStyle(.secondary) }
        }.frame(maxWidth: .infinity, alignment: .leading)
    }
}

struct MiniHistoryView: View {
    @EnvironmentObject var store: ResourceStore
    let title: String
    let samples: [CPUSample]
    var pressure = false
    var body: some View {
        UsageHistoryChart(title: title, value: "", samples: samples, now: store.now, pressure: pressure, compact: true)
    }
}

struct CPUSplitView: View {
    let cpu: CPUBreakdown?
    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            if let user = cpu?.user_percent, let system = cpu?.system_percent, let idle = cpu?.idle_percent {
                GeometryReader { bounds in
                    HStack(spacing: 0) {
                        Rectangle().fill(Color.accentColor).frame(width: bounds.size.width * max(0, min(100, user)) / 100)
                        Rectangle().fill(Color.purple).frame(width: bounds.size.width * max(0, min(100, system)) / 100)
                        Rectangle().fill(.quaternary)
                    }.clipShape(Capsule())
                }.frame(height: 6)
                HStack(spacing: 14) {
                    Label("Usuario " + Format.percent(user), systemImage: "person")
                    Label("Sistema " + Format.percent(system), systemImage: "gearshape")
                    Label("Libre " + Format.percent(idle), systemImage: "circle.dotted")
                    Spacer()
                    Text("Ventana " + (cpu?.duration_seconds.map { Format.number($0) + " s" } ?? "—"))
                }.font(.system(size: 11)).foregroundStyle(.secondary)
            } else {
                Text("CPU: esperando una ventana actual de medición…").font(.system(size: 11)).foregroundStyle(.secondary)
            }
        }
    }
}

struct CPUCoverageView: View {
    let snapshot: Snapshot
    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            if let coverage = snapshot.process_coverage {
                HStack {
                    Text("Carga acumulada por tipo de trabajo").font(.system(size: 12, weight: .semibold))
                    Spacer()
                    Text(coverage.capacity_percent.map { Format.percent($0) + " medido en procesos" } ?? "Sin intervalos de procesos")
                        .font(.system(size: 11)).foregroundStyle(.secondary)
                }
                LazyVGrid(columns: [GridItem(.adaptive(minimum: 115), spacing: 12)], alignment: .leading, spacing: 8) {
                    ForEach(coverage.families ?? [], id: \.id) { family in
                        VStack(alignment: .leading, spacing: 3) {
                            Text(familyName(family.id)).font(.system(size: 11)).foregroundStyle(.secondary)
                            Text(family.capacity_percent.map(Format.percent) ?? "—").font(.system(size: 15, weight: .medium)).monospacedDigit()
                            Text("\(family.process_count ?? 0) procesos").font(.system(size: 10)).foregroundStyle(.secondary)
                        }
                    }
                }
                Text("\(coverage.measured_count ?? 0) de \(coverage.inventory_count ?? snapshot.processes.count) con intervalo · \(coverage.fallback_count ?? 0) estimados · \(coverage.unavailable_count ?? 0) sin lectura")
                    .font(.system(size: 11)).foregroundStyle(.secondary)
                Text("La CPU del equipo incluye trabajo del sistema. Los procesos usan otras ventanas; la diferencia no se puede asignar a una aplicación.")
                    .font(.system(size: 11)).foregroundStyle(.secondary)
                    .help((coverage.limitations ?? []).joined(separator: "\n"))
            } else {
                Text("El motor no informa cobertura de procesos. Actualiza Recursos para explicar la carga acumulada.")
                    .font(.system(size: 12)).foregroundStyle(.secondary)
            }
        }
    }

    private func familyName(_ id: String) -> String {
        ["compiler": "Compilación", "browser": "Navegadores", "agent": "Agentes", "virtualization": "Virtualización", "other": "Otros"][id] ?? id
    }
}

struct MemoryBreakdownView: View {
    let memory: MemoryMetric?
    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text("Memoria por uso").font(.system(size: 12, weight: .semibold))
            HStack(alignment: .top, spacing: 16) {
                component("Apps", memory?.app_bytes, symbol: "app")
                component("Cableada", memory?.wired_bytes, symbol: "lock")
                component("Comprimida", memory?.compressed_bytes, symbol: "archivebox")
                component("Caché", memory?.cache_bytes, symbol: "internaldrive")
            }
            Text("Caché reutilizable y swap se muestran por separado. Memoria residente por proceso puede compartir páginas.")
                .font(.system(size: 11)).foregroundStyle(.secondary)
            if let occupied = memory?.occupied_including_cache_bytes {
                Text("Ocupada incluyendo caché: " + Format.memory(occupied)).font(.caption).foregroundStyle(.secondary)
            }
        }
    }
    private func component(_ label: String, _ bytes: Int64?, symbol: String) -> some View {
        VStack(alignment: .leading, spacing: 3) {
            Label(label, systemImage: symbol).font(.system(size: 11)).foregroundStyle(.secondary)
            Text(bytes.map(Format.memory) ?? "—").font(.system(size: 13, weight: .medium)).monospacedDigit()
        }.frame(maxWidth: .infinity, alignment: .leading)
    }
}
