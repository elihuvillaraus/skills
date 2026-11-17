import AppKit
import SwiftUI

struct CPUExplanationView: View {
    let cpu: Double
    let cores: Int
    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text("Capacidad utilizada").font(.system(size: 12, weight: .semibold))
            ProgressView(value: min(100, max(0, CPUCapacity.percent(cpu, cores: cores))), total: 100)
                .accessibilityLabel("Porcentaje de capacidad total")
            Text("\(Format.number(CPUCapacity.equivalents(cpu), decimals: 3)) de \(cores) núcleos equivalentes · \(Format.number(CPUCapacity.percent(cpu, cores: cores), decimals: 2) + "%") del equipo")
            Text("\(Format.percent(cpu)) suma el uso de cada núcleo; puede superar 100%.").foregroundStyle(.secondary)
        }.font(.system(size: 12)).textSelection(.enabled)
    }
}

struct HardwareView: View {
    @EnvironmentObject private var store: ResourceStore
    let system: SystemState
    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 22) {
                MetricsStrip(system: system)
                MemoryBreakdownView(memory: system.memory)
                if let groups = system.core_groups, !groups.isEmpty {
                    Text(groups.map { "\($0.cores) \($0.name)" }.joined(separator: " · ")).font(.system(size: 13, weight: .medium))
                }
                CoreActivityView(system: system)
                Text("Los números identifican núcleos del sistema. No indican a qué grupo pertenece cada uno.").font(.system(size: 12)).foregroundStyle(.secondary)
                Divider()
                HStack(alignment: .top, spacing: 30) {
                    MetricView(title: "GPU global", value: system.gpu?.percent.map(Format.percent) ?? "No disponible", detail: system.gpu?.status ?? "El motor aún no proporciona esta lectura.")
                    MetricView(title: "RAM comprimida", value: Format.memory(system.compressed_bytes), detail: "Swap: \(Format.memory(system.swap_bytes))")
                }
                Text("GPU por proceso y asignación de procesos a Super/Performance: no disponibles con la medición actual. La potencia y frecuencia requieren otra fuente de medición con permisos elevados.")
                    .font(.system(size: 12)).foregroundStyle(.secondary).textSelection(.enabled)
                if let measurement = system.measurement { Text(measurement).font(.system(size: 12)).foregroundStyle(.secondary) }
            }.padding(.bottom, 12)
        }.frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .topLeading)
    }
}

struct CoreActivityView: View {
    @EnvironmentObject private var store: ResourceStore
    let system: SystemState
    var compact = false

    private var bars: [CoreActivityBar] {
        CoreActivityPresentation.bars(system: system, now: store.now.timeIntervalSince1970, paused: store.paused, failed: store.error != nil)
    }
    private var valid: Bool { bars.contains { $0.value != nil } }
    private var unavailableReason: String {
        if store.paused { return "Lectura pausada" }
        if store.error != nil { return "Lectura no disponible" }
        if system.per_core_measurement?.status == "error" { return system.per_core_measurement?.reason ?? "Sensor no disponible" }
        return "Sin lectura actual"
    }

    var body: some View {
        VStack(alignment: .leading, spacing: compact ? 5 : 10) {
            HStack {
                Text("Actividad por núcleo").font(.system(size: compact ? 12 : 13, weight: .semibold))
                Spacer(minLength: 4)
                Text(valid ? "0–100%" : unavailableReason).font(.system(size: 11)).foregroundStyle(.secondary).lineLimit(1)
            }
            if bars.isEmpty {
                Text(unavailableReason).font(.system(size: 12)).foregroundStyle(.secondary)
            } else {
                LazyVGrid(columns: [GridItem(.adaptive(minimum: compact ? 76 : 95), spacing: compact ? 8 : 16)], spacing: compact ? 8 : 16) {
                    ForEach(bars) { bar in
                        VStack(alignment: .leading, spacing: compact ? 3 : 7) {
                            HStack(spacing: 3) {
                                Text("N\(bar.index + 1)").lineLimit(1).fixedSize(horizontal: true, vertical: false)
                                Spacer(minLength: 1)
                                Text(bar.value.map(Format.percent) ?? "—").lineLimit(1).fixedSize(horizontal: true, vertical: false)
                            }.font(.system(size: 11)).monospacedDigit()
                            if let value = bar.value {
                                ProgressView(value: min(100, max(0, value)), total: 100)
                                    .accessibilityLabel("Núcleo \(bar.index + 1), \(Format.percent(value))")
                            } else {
                                Capsule().fill(.quaternary).frame(height: 4)
                                    .accessibilityLabel("Núcleo \(bar.index + 1), sin lectura actual")
                            }
                        }
                    }
                }
            }
            if let timestamp = system.per_core_measurement?.measured_at, timestamp.isFinite, timestamp > 0 {
                Text("Observada " + Date(timeIntervalSince1970: timestamp).formatted(date: .omitted, time: .standard) + (valid ? " · intervalo \(Format.number(system.per_core_measurement?.duration_seconds ?? 0)) s" : " · no actual"))
                    .font(.system(size: 11)).foregroundStyle(.secondary)
            }
        }.frame(maxWidth: .infinity, alignment: .leading)
    }
}

struct AgentDetailView: View {
    @EnvironmentObject var store: ResourceStore
    let row: ResourceRow
    @State private var pending: ActionPayload?
    @State private var outcome: String?
    var record: ProcessRecord? { store.detail.flatMap { $0.pid == row.pid && $0.start == row.start ? $0 : nil } ?? row.process }
    var isPriority: Bool { pending?.kind == "priority" || pending?.kind == "process-priority" }
    var body: some View {
        VStack(alignment: .leading, spacing: 13) {
            Divider()
            HStack {
                Text("Origen del consumo").font(.system(size: 13, weight: .semibold))
                Spacer()
                Button { Task { await store.loadDetail() } } label: { Image(systemName: "arrow.clockwise") }.help("Actualizar detalle")
            }
            if let date = store.detailTimestamp {
                Text("Detalle: " + date.formatted(date: .omitted, time: .standard)).font(.system(size: 12, weight: .medium))
                if let timestamp = store.snapshot?.timestamp {
                    Text("Tabla: " + Date(timeIntervalSince1970: timestamp).formatted(date: .omitted, time: .standard) + ". El detalle se mide por separado, incluso con la tabla en pausa.").font(.system(size: 11)).foregroundStyle(.secondary)
                }
            }
            if store.detailLoading { ProgressView().controlSize(.small) }
            if let record {
                DetailLine(title: "CPU propia · 1 núcleo", value: Format.percent(record.own_cpu ?? record.cpu))
                DetailLine(title: record.descendants_truncated == true ? "CPU hijos · parcial" : "CPU hijos · 1 núcleo", value: record.children_cpu.map(Format.percent) ?? "Sin lectura")
                DetailLine(title: "RAM propia", value: Format.residentMemory(record.rss_bytes))
                DetailLine(title: record.descendants_truncated == true ? "RAM con hijos (parcial)" : "RAM con hijos", value: record.tree_rss_bytes.map(Format.residentMemory) ?? "Sin lectura")
                if let seconds = record.cpu_seconds { DetailLine(title: "CPU acumulada", value: Format.duration(seconds)) }
                if record.descendants_truncated == true {
                    Text("Total parcial: se midieron hasta 128 de \(record.descendant_count ?? 128) descendientes. El resto no está incluido.").font(.system(size: 12)).foregroundStyle(.secondary)
                }
                Text(record.cpu_method ?? "Lectura suavizada de ps; espera otra observación.").font(.system(size: 12)).foregroundStyle(.secondary)
                if let seconds = record.observed_seconds { Text("Ventana observada: \(Format.duration(seconds))").font(.system(size: 12)).foregroundStyle(.secondary) }
                if let last = record.last_cpu_activity {
                    Text("Última CPU significativa observada: " + Date(timeIntervalSince1970: last).formatted(date: .omitted, time: .standard)).font(.system(size: 12))
                } else if let since = record.observed_since {
                    Text("Sin CPU significativa observada desde " + Date(timeIntervalSince1970: since).formatted(date: .omitted, time: .standard)).font(.system(size: 12))
                }
                Text(record.activity ?? "No se ha observado suficiente actividad para clasificar esta sesión.").font(.system(size: 12))
                Text("La antigüedad mide cuánto lleva abierto. No prueba abandono. RAM con hijos suma páginas residentes que pueden compartirse.").font(.system(size: 12)).foregroundStyle(.secondary)
                if let ports = record.ports, !ports.isEmpty {
                    Text("Puertos en escucha").font(.system(size: 12, weight: .semibold))
                    Text(ports.joined(separator: "\n")).font(.system(size: 11, design: .monospaced)).textSelection(.enabled)
                }
                if record.can_stop == true {
                    Button(record.provider != nil ? "Reducir prioridad de la raíz…" : "Reducir prioridad…") { pending = ActionPayload(kind: record.provider != nil ? "priority" : "process-priority", pid: row.pid, start: row.start) }
                        .disabled(store.actionRunning)
                    if record.provider == nil {
                        Button("Detener este proceso…", role: .destructive) { pending = ActionPayload(kind: "process", pid: row.pid, start: row.start) }
                            .disabled(store.actionRunning)
                    }
                }
                if let reason = record.action_blocked_reason { Text(reason).font(.system(size: 12)).foregroundStyle(.secondary) }
                if let descendants = record.descendants {
                    Text("Procesos hijos mostrados · \(descendants.count) de \(record.descendant_count ?? descendants.count)").font(.system(size: 12, weight: .semibold))
                    if descendants.isEmpty { Text("Sin descendientes vivos en esta lectura.").font(.system(size: 12)).foregroundStyle(.secondary) }
                    ForEach(descendants) { child in
                        VStack(alignment: .leading, spacing: 6) {
                            Text(child.name).font(.system(size: 12, weight: .medium)).textSelection(.enabled)
                            Text("PID \(child.pid) · padre \(child.ppid) · \(Format.percent(child.cpu)) · \(Format.residentMemory(child.rss_bytes))").font(.system(size: 11)).monospacedDigit()
                            Text("Antigüedad \(child.age) · estado \(child.state)").font(.system(size: 11)).foregroundStyle(.secondary)
                            if let method = child.cpu_method { Text(method).font(.system(size: 11)).foregroundStyle(.secondary) }
                            if let ports = child.ports, !ports.isEmpty { Text(ports.joined(separator: ", ")).font(.system(size: 11, design: .monospaced)).textSelection(.enabled) }
                            HStack {
                                Button("Copiar PID") { store.copy(String(child.pid)) }
                                Spacer()
                                Button("Detener…", role: .destructive) {
                                    pending = record.provider != nil ? ActionPayload(kind: "agent-child", pid: child.pid, start: child.start, owner_pid: row.pid, owner_start: row.start) : ActionPayload(kind: "process", pid: child.pid, start: child.start)
                                }.disabled(store.actionRunning || child.can_stop != true)
                            }.font(.system(size: 11))
                            if let reason = child.action_blocked_reason { Text(reason).font(.system(size: 11)).foregroundStyle(.secondary) }
                            Divider()
                        }
                    }
                }
            }
            if let error = store.detailError { Text(error).font(.system(size: 12)).foregroundStyle(.orange) }
            if let outcome { Text(outcome).font(.system(size: 12)).textSelection(.enabled) }
        }
        .alert(isPriority ? "Reducir prioridad" : "Detener proceso seleccionado", isPresented: Binding(get: { pending != nil }, set: { if !$0 { pending = nil } })) {
            Button("Volver", role: .cancel) { pending = nil }
            Button("Aplicar", role: isPriority ? nil : .destructive) {
                if let payload = pending {
                    Task {
                        store.actionRunning = true
                        outcome = await store.performPayload(payload)
                        store.actionRunning = false
                        await store.refresh(force: true)
                        await store.loadDetail()
                    }
                }
                pending = nil
            }
        } message: {
            Text(isPriority ? "Se reducirá la prioridad solo del PID seleccionado para favorecer otras tareas. Los hijos existentes conservan su prioridad. No es un límite de CPU." : "Se enviará SIGTERM únicamente al PID seleccionado. Puede interrumpir trabajo sin guardar. El motor comprobará identidad, usuario y protecciones. No cerrará otros procesos automáticamente.")
        }
    }
}

struct OptimizationView: View {
    @EnvironmentObject var store: ResourceStore
    @Environment(\.dismiss) var dismiss
    @State private var selected = Set<String>()
    @State private var confirm = false
    // Freeze the review list: refreshing must not silently change selected targets.
    @State private var candidates: [OptimizationCandidate] = []
    var chosen: [OptimizationCandidate] { candidates.filter { selected.contains($0.id) } }
    func setSelected(_ candidate: OptimizationCandidate, _ enabled: Bool) {
        if !enabled { selected.remove(candidate.id); return }
        for other in candidates where other.id != candidate.id {
            if let pid = candidate.payload.pid, pid == other.payload.pid { selected.remove(other.id) }
        }
        selected.insert(candidate.id)
    }
    var body: some View {
        VStack(alignment: .leading, spacing: 16) {
            HStack { Text("Revisar optimización").font(.title2.weight(.semibold)); Spacer(); Button("Cerrar") { dismiss() }.disabled(store.actionRunning) }
            Text("Selecciona qué cambiar. El consumo y la antigüedad no prueban que una tarea esté abandonada.").foregroundStyle(.secondary)
            if !store.optimizationResults.isEmpty {
                ScrollView {
                    VStack(alignment: .leading, spacing: 9) {
                        ForEach(Array(store.optimizationResults.enumerated()), id: \.offset) { _, result in
                            Label(result, systemImage: result.contains("Error:") ? "exclamationmark.triangle" : "checkmark.circle").textSelection(.enabled)
                        }
                    }.frame(maxWidth: .infinity, alignment: .leading).padding(10)
                }.frame(maxHeight: 140).background(.quaternary.opacity(0.4), in: RoundedRectangle(cornerRadius: 8))
            }
            ScrollView {
                VStack(alignment: .leading, spacing: 15) {
                    if candidates.isEmpty { Text("Sin acciones disponibles en esta lectura. Actualiza para volver a analizar.") }
                    ForEach(candidates) { candidate in
                        Toggle(isOn: Binding(get: { selected.contains(candidate.id) }, set: { setSelected(candidate, $0) })) {
                            VStack(alignment: .leading, spacing: 5) {
                                Text(candidate.title).fontWeight(.medium)
                                Text(candidate.reason).foregroundStyle(.secondary)
                                Text(candidate.effect).font(.system(size: 12)).foregroundStyle(.secondary)
                            }
                        }.toggleStyle(.checkbox).disabled(store.actionRunning || !store.optimizationResults.isEmpty)
                        Divider()
                    }
                }.padding(3)
            }
            HStack {
                Button("Volver a analizar") { Task { await store.refresh(force: true); candidates = store.snapshot?.optimization ?? []; selected = []; store.optimizationResults = [] } }.disabled(store.actionRunning)
                Spacer()
                if store.actionRunning { ProgressView().controlSize(.small) }
                Button("Aplicar selección (\(chosen.count))") { confirm = true }
                    .buttonStyle(.borderedProminent).disabled(chosen.isEmpty || store.actionRunning || !store.optimizationResults.isEmpty)
            }
        }.padding(24).frame(width: 680, height: 560)
        .onAppear { candidates = store.snapshot?.optimization ?? []; store.optimizationResults = [] }
        .interactiveDismissDisabled(store.actionRunning)
        .alert("Aplicar acciones seleccionadas", isPresented: $confirm) {
            Button("Volver", role: .cancel) { }
            Button("Aplicar", role: .destructive) { let actions = chosen; Task { await store.applyOptimization(actions) } }
        } message: { Text("Se aplicará la selección a \(chosen.count) objetivos indicados. Cerrar tareas puede interrumpir trabajo sin guardar. Cada identidad y protección se comprobará de nuevo; verás un resultado por acción.") }
    }
}
