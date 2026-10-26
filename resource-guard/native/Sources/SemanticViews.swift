import AppKit
import Charts
import SwiftUI

struct StateLabel: View {
    let presentation: ResourcePresentation
    var body: some View {
        Label {
            Text(presentation.label).foregroundStyle(.primary)
        } icon: {
            Image(systemName: presentation.symbol).foregroundStyle(presentation.color)
        }
            .help(presentation.reason)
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

struct MiniHistoryView: View {
    let title: String
    let samples: [CPUSample]
    var pressure = false
    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            Text(title).font(.system(size: 11, weight: .medium)).foregroundStyle(.secondary)
            if samples.count > 1 {
                Chart(samples.suffix(45)) { point in
                    LineMark(x: .value("Hora", point.date), y: .value(title, point.value), series: .value("Tramo", point.segment))
                        .foregroundStyle(Color.accentColor)
                        .symbol(.circle).symbolSize(6)
                }
                .chartYScale(domain: pressure ? 1...3 : 0...100)
                .chartXAxis(.hidden).chartYAxis(.hidden)
                .accessibilityLabel(pressure ? "Historial de presión: 1 normal, 2 advertencia, 3 crítica. Los huecos no se unen." : "Historial real de \(title), de 0 a 100 por ciento. Los huecos no se unen.")
                .frame(height: 32)
            } else {
                Text("Esperando más lecturas").font(.system(size: 11)).foregroundStyle(.secondary).frame(height: 32)
            }
        }
    }
}

struct CPUCoverageView: View {
    let snapshot: Snapshot
    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            if let cpu = snapshot.system.cpu_breakdown {
                HStack(spacing: 16) {
                    Label("Usuario " + (cpu.user_percent.map(Format.percent) ?? "—"), systemImage: "person")
                    Label("Sistema " + (cpu.system_percent.map(Format.percent) ?? "—"), systemImage: "gearshape")
                    Label("Libre " + (cpu.idle_percent.map(Format.percent) ?? "—"), systemImage: "circle.dotted")
                }.font(.system(size: 12)).foregroundStyle(.secondary)
            }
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
        }
    }
    private func component(_ label: String, _ bytes: Int64?, symbol: String) -> some View {
        VStack(alignment: .leading, spacing: 3) {
            Label(label, systemImage: symbol).font(.system(size: 11)).foregroundStyle(.secondary)
            Text(bytes.map(Format.memory) ?? "—").font(.system(size: 13, weight: .medium)).monospacedDigit()
        }.frame(maxWidth: .infinity, alignment: .leading)
    }
}
