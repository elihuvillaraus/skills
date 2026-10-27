import AppKit
import Charts
import Combine
import SwiftUI

struct MainView: View {
    @EnvironmentObject var store: ResourceStore
    @State private var confirmAction: ResourceRow?

    var body: some View {
        GeometryReader { bounds in
        NavigationSplitView {
            SidebarView()
                .navigationSplitViewColumnWidth(min: 180, ideal: 200, max: 230)
        } detail: {
            VStack(spacing: 0) {
                content(availableHeight: bounds.size.height)
                footer
            }
            .frame(height: bounds.size.height, alignment: .top)
            .navigationTitle(store.section.rawValue)
            .searchable(text: $store.search, placement: .toolbar, prompt: "Buscar tarea, proyecto o PID")
            .toolbar {
                ToolbarItemGroup(placement: .primaryAction) {
                    Button("Optimizar…", systemImage: "slider.horizontal.3") { store.showOptimization = true }.disabled(store.snapshot == nil || store.actionRunning || store.section == .storage)
                    Button { Task { if store.section == .storage { await store.storage.refreshVolumes() } else { await store.refresh(force: true) } } } label: { Image(systemName: "arrow.clockwise") }
                        .help("Actualizar · ⌘R").accessibilityLabel("Actualizar").disabled(store.refreshing)
                    Button { store.paused.toggle() } label: { Image(systemName: store.paused ? "play" : "pause") }
                        .help(store.paused ? "Reanudar lecturas" : "Pausar lecturas").accessibilityLabel(store.paused ? "Reanudar lecturas" : "Pausar lecturas")
                    Button { store.showInspector.toggle() } label: { Image(systemName: "sidebar.right") }
                        .help("Mostrar u ocultar el inspector").accessibilityLabel("Mostrar u ocultar el inspector")
                }
            }
        }
        .navigationSplitViewStyle(.balanced)
        .frame(width: bounds.size.width, height: bounds.size.height)
        }
        .inspector(isPresented: $store.showInspector) {
            if store.section == .storage {
                StorageInspectorView(storage: store.storage)
            } else if store.section == .alerts {
                AlertInspectorView()
            } else if let row = store.selected {
                InspectorView(row: row) { confirmAction = row }
            } else {
                VStack(spacing: 12) {
                    Image(systemName: "cursorarrow.click").font(.system(size: 27)).foregroundStyle(.tertiary)
                    Text("Selecciona una tarea").font(.headline)
                    Text("Su origen, detalles y acciones aparecerán aquí.")
                        .font(.system(size: 13)).foregroundStyle(.secondary).multilineTextAlignment(.center)
                }.padding(28).frame(maxWidth: .infinity, maxHeight: .infinity)
            }
        }
        .inspectorColumnWidth(min: 265, ideal: 290, max: 350)
        .frame(minWidth: 980, minHeight: 640)
        #if DEBUG
        .preferredColorScheme(store.captureColorScheme)
        .saturation(store.captureMonochrome ? 0 : 1)
        #endif
        .sheet(isPresented: $store.showOptimization) { OptimizationView().environmentObject(store) }
        .task(id: store.selectedID) { await store.loadDetail() }
        .onChange(of: store.section) { _, _ in store.search = ""; if store.section != .processes { store.selectedID = nil } }
        .onChange(of: store.selectedID) { _, _ in store.selectedMemberIdentity = store.selected.map { ProcessIdentity(pid: $0.pid, start: $0.start) } }
        .task {
            await store.start()
            #if DEBUG
            await CaptureCoordinator.run(store: store)
            #endif
        }
        .onReceive(NotificationCenter.default.publisher(for: NSWindow.didChangeOcclusionStateNotification)) { _ in store.updateObservation() }
        .onReceive(NotificationCenter.default.publisher(for: NSWindow.didMiniaturizeNotification)) { _ in store.updateObservation() }
        .onReceive(NotificationCenter.default.publisher(for: NSApplication.didBecomeActiveNotification)) { _ in
            Task { await store.visibilityChanged(active: true) }
        }
        .onReceive(NSWorkspace.shared.notificationCenter.publisher(for: NSWorkspace.didWakeNotification)) { _ in
            store.invalidateCPU()
            Task { await store.refreshCPU() }
        }
        .onReceive(NotificationCenter.default.publisher(for: NSApplication.didResignActiveNotification)) { _ in
            Task { await store.visibilityChanged(active: false) }
        }
        .alert(confirmAction?.actionTitle ?? "Confirmar acción", isPresented: Binding(
            get: { confirmAction != nil }, set: { if !$0 { confirmAction = nil } }
        )) {
            Button("Volver", role: .cancel) { confirmAction = nil }
            Button(confirmAction?.actionTitle ?? "Continuar", role: .destructive) {
                if let row = confirmAction { Task { await store.perform(row) } }
                confirmAction = nil
            }
        } message: {
            if let row = confirmAction {
                Text(row.process?.provider != nil ? "Se enviará SIGTERM únicamente a la raíz de \(row.title), PID \(row.pid). Sus hijos pueden continuar. Puede interrumpir trabajo sin guardar; se comprobará el resultado al actualizar." : row.deviceID.isEmpty ? "Se detendrá únicamente \(row.title). Puede interrumpir trabajo sin guardar." : "Se apagarán las apps y servicios de \(row.title). El motor volverá a comprobar que Maestro no esté activo.")
            }
        }
    }

    private func content(availableHeight: CGFloat) -> some View {
        VStack(alignment: .leading, spacing: 14) {
            if let error = store.error {
                MessageBanner(text: error, isError: true) { Task { await store.refresh(force: true) } }
            } else if let message = store.message {
                MessageBanner(text: message, isError: false) { store.message = nil }
            }
            HStack(alignment: .top) {
                VStack(alignment: .leading, spacing: 6) {
                    Text(store.section.title).font(.system(size: 24, weight: .semibold)).tracking(-0.5)
                    Text(store.section.detail).font(.system(size: 13)).foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)
                }
                Spacer(minLength: 12)
                if store.refreshing { ProgressView().controlSize(.small).padding(.top, 4) }
            }
            if let snapshot = store.snapshot {
                if store.section == .overview {
                    ScrollView {
                        VStack(alignment: .leading, spacing: 12) {
                            HStack {
                                StateLabel(presentation: store.memoryPresentation).font(.system(size: 12))
                                Spacer()
                                Button("Revisar acciones…") { store.showOptimization = true }.disabled(store.actionRunning)
                            }
                            MetricsStrip(system: store.displaySystem ?? snapshot.system)
                            Text("RAM y procesos: tabla " + Date(timeIntervalSince1970: snapshot.timestamp).formatted(date: .omitted, time: .standard) + (store.now.timeIntervalSince1970 - snapshot.timestamp >= 24 ? " · datos retenidos" : ""))
                                .font(.system(size: 10)).foregroundStyle(.secondary)
                            CPUSplitView(cpu: store.displaySystem?.cpu_breakdown)
                            HStack(alignment: .top, spacing: 22) {
                                UsageHistoryChart(title: "CPU · equipo", value: store.currentCPU.map(Format.percent) ?? "—", samples: store.history, now: store.now)
                                UsageHistoryChart(title: "GPU · global", value: store.currentGPU.map(Format.percent) ?? "—", samples: store.gpuHistory, now: store.now, tint: .teal, caption: "0–100% · GPU de tabla " + Date(timeIntervalSince1970: snapshot.timestamp).formatted(date: .omitted, time: .standard))
                            }
                            DisclosureGroup("Memoria, cobertura y sesiones") {
                                VStack(alignment: .leading, spacing: 16) {
                                    MemoryConditionView()
                                    CPUCoverageView(snapshot: snapshot)
                                    MemoryBreakdownView(memory: snapshot.system.memory)
                                    MiniHistoryView(title: "Presión de memoria", samples: store.memoryHistory, pressure: true)
                                    HStack {
                                        CountLine(title: "Agentes", count: snapshot.agents?.count ?? snapshot.claude.count)
                                        CountLine(title: "Pruebas", count: store.activeTests)
                                        Button("Núcleos y GPU") { store.section = .hardware }.buttonStyle(.link)
                                    }
                                }.padding(.top, 10)
                            }.font(.system(size: 12))
                        }.padding(.trailing, 6)
                    }.frame(height: min(370, max(220, availableHeight - 420)))
                }
                if store.section == .storage {
                    StorageView(storage: store.storage)
                } else if store.section == .projects {
                    ProjectsView()
                } else if store.section == .alerts {
                    AlertsView()
                } else if store.section == .docker {
                    DockerView()
                } else if store.section == .hardware {
                    HardwareView(system: store.displaySystem ?? snapshot.system)
                } else {
                HStack {
                    Text(store.section == .overview ? "Mayor consumo" : store.section.rawValue).font(.headline)
                    Spacer()
                    Text("\(store.rows.count) visibles de \(snapshot.count(store.section)) tareas").font(.system(size: 12)).foregroundStyle(.secondary)
                }
                ResourceTable(rows: store.rows)
                    .overlay { if store.rows.isEmpty { EmptySectionView(section: store.section, searching: !store.search.isEmpty) } }
                if store.section == .processes { OriginCoverageView() }
                if store.section == .tests {
                    HistoryView(jobs: snapshot.jobs.filter { !$0.isActive })
                }
                }
            } else if store.error == nil {
                Spacer()
                ProgressView("Conectando con el motor local…").frame(maxWidth: .infinity)
                Spacer()
            } else { Spacer() }
        }
        .padding(20)
        .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .topLeading)
        .background(Color(nsColor: .windowBackgroundColor))
    }

    private var footer: some View {
        HStack(spacing: 7) {
            StateLabel(presentation: store.observationPresentation)
            if let timestamp = store.liveCPU?.cpu_breakdown.measured_at {
                Text("· CPU " + Date(timeIntervalSince1970: timestamp).formatted(date: .omitted, time: .standard)).monospacedDigit()
            }
            Spacer()
            Text("CPU equipo: 100% = toda la capacidad")
        }
        .font(.system(size: 12)).foregroundStyle(.secondary)
        .padding(.horizontal, 24).padding(.vertical, 9)
        .background(.bar)
        .overlay(alignment: .top) { Divider() }
    }
}

struct SidebarView: View {
    @EnvironmentObject var store: ResourceStore
    var body: some View {
        List(selection: $store.section) {
            SwiftUI.Section("Este Mac") {
                ForEach(Section.allCases) { section in
                    HStack {
                        Label(section.rawValue, systemImage: section.symbol)
                        Spacer(minLength: 4)
                        if section != .overview, section != .storage, let count = store.snapshot?.count(section) {
                            Text("\(count)").font(.system(size: 12)).monospacedDigit().foregroundStyle(.secondary)
                        }
                    }.tag(section).padding(.vertical, 3)
                }
            }
        }
        .listStyle(.sidebar)
        .safeAreaInset(edge: .bottom) {
            VStack(alignment: .leading, spacing: 5) {
                Divider().padding(.bottom, 8)
                Label("Recursos", systemImage: "waveform.path.ecg").font(.system(size: 13, weight: .medium))
                if let s = store.snapshot?.system {
                    Text("\(s.cores) núcleos · \(Format.memory(s.total_bytes))").font(.system(size: 12)).foregroundStyle(.secondary)
                }
            }.padding(.horizontal, 18).padding(.bottom, 18)
        }
    }
}

struct MetricView: View {
    let title: String
    let value: String
    let detail: String
    var tint: Color = .primary
    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            Text(title).font(.system(size: 12)).foregroundStyle(.secondary)
            Text(value).font(.system(size: 27, weight: .medium)).monospacedDigit().tracking(-0.6).foregroundStyle(tint).lineLimit(1).minimumScaleFactor(0.8)
            Text(detail).font(.system(size: 12)).foregroundStyle(.secondary).lineLimit(2)
        }.frame(maxWidth: .infinity, alignment: .leading)
    }
}

struct MetricsStrip: View {
    let system: SystemState
    var body: some View {
        HStack(alignment: .top, spacing: 18) {
            MetricView(title: "CPU total", value: system.cpu_percent.map(Format.percent) ?? "—", detail: system.cpu_percent.map { Format.number($0 * Double(system.cores) / 100, decimals: 2) + " de \(system.cores) núcleos eq." } ?? "\(system.cores) núcleos", tint: .accentColor)
            MetricView(title: "Memoria ocupada", value: system.memory == nil ? Format.memory(system.used_bytes) : system.memory?.occupied_including_cache_bytes.map(Format.memory) ?? "—", detail: "De \(Format.memory(system.total_bytes)) · incluye caché")
            MetricView(title: "Swap usado", value: system.memory == nil ? Format.memory(system.swap_bytes) : system.memory?.swap_bytes.map(Format.memory) ?? "—", detail: (system.memory == nil ? Format.memory(system.compressed_bytes) : system.memory?.compressed_bytes.map(Format.memory) ?? "—") + " comprimidos")
            MetricView(title: "Carga de 1 minuto", value: Format.number(system.load.first ?? 0), detail: "Referencia: \(system.cores) núcleos")
        }.padding(.bottom, 19).overlay(alignment: .bottom) { Divider() }
    }
}

struct CountLine: View {
    let title: String
    let count: Int
    var body: some View {
        HStack { Text(title).foregroundStyle(.secondary); Spacer(); Text("\(count)").monospacedDigit().fontWeight(.medium) }.font(.system(size: 12))
    }
}

struct ResourceTable: View {
    @EnvironmentObject var store: ResourceStore
    let rows: [ResourceRow]
    @State private var sortOrder = [KeyPathComparator(\ResourceRow.cpu, order: .reverse)]
    var body: some View {
        Table(rows.sorted(using: sortOrder), selection: $store.selectedID, sortOrder: $sortOrder) {
            TableColumn("Tarea / origen", value: \.title) { row in
                HStack(spacing: 10) {
                    Image(systemName: row.section == .overview || row.section == .processes ? "app" : row.section.symbol)
                        .font(.system(size: 16)).foregroundStyle(Color.accentColor).frame(width: 22)
                    VStack(alignment: .leading, spacing: 3) {
                        Text(row.title).font(.system(size: 13, weight: .medium)).lineLimit(1)
                        Text(row.process == nil ? row.subtitle : row.process?.origin?.label ?? (row.cwd.isEmpty ? "Origen desconocido" : row.cwd)).help([row.process?.origin?.canonical_path ?? row.cwd, row.process?.origin?.cwd ?? "", row.process?.origin?.observed_at.map { Date(timeIntervalSince1970: $0).formatted() } ?? "", row.process?.origin?.reason ?? ""].joined(separator: " · ")).font(.system(size: 12)).foregroundStyle(.secondary).lineLimit(1)
                    }.padding(.vertical, 4)
                }
                .contextMenu {
                    Button("Copiar nombre") { store.copy(row.title) }
                    if row.hasPID { Button("Copiar PID") { store.copy(String(row.pid)) } }
                    if !row.command.isEmpty { Button("Copiar comando") { store.copy(row.command) } }
                    if !row.cwd.isEmpty { Button("Copiar ruta completa") { store.copy(row.cwd) }; Button("Mostrar proyecto en Finder") { store.reveal(row.cwd) } }
                }
            }.width(min: 130, ideal: 240)
            TableColumn("Estado", value: \.status) { row in
                StateLabel(presentation: store.rowPresentation(row)).font(.system(size: 11)).lineLimit(1)
            }.width(min: 78, ideal: 95, max: 115)
            TableColumn("CPU equipo", value: \.cpu) { row in
                VStack(alignment: .trailing, spacing: 3) {
                    Text(row.hasProcessMetrics ? (row.process?.cpu_status == "fallback" ? "≈ " : "") + Format.number(CPUCapacity.percent(row.cpu, cores: store.snapshot?.system.cores ?? 1), decimals: 2) + "%" : "—").font(.system(size: 13)).monospacedDigit()
                    if row.hasProcessMetrics { Text(Format.number(CPUCapacity.equivalents(row.cpu), decimals: 2) + " núcl.").font(.system(size: 10)).foregroundStyle(.secondary) }
                }.help("\(Format.percent(row.cpu)) al sumar núcleos; 100% equivale a un núcleo. En agentes incluye hijos.").frame(maxWidth: .infinity, alignment: .trailing)
            }.width(min: 78, ideal: 85, max: 100)
            TableColumn("RAM", value: \.memory) { row in
                Text(row.hasProcessMetrics ? Format.residentMemory(row.memory) : "—").font(.system(size: 13)).monospacedDigit().frame(maxWidth: .infinity, alignment: .trailing)
            }.width(min: 70, ideal: 85, max: 100)
            TableColumn("PID", value: \.pid) { row in
                Text(row.hasPID ? String(row.pid) : "—").font(.system(size: 12)).monospacedDigit().foregroundStyle(.secondary).frame(maxWidth: .infinity, alignment: .trailing)
            }.width(min: 50, ideal: 57, max: 70)
        }
        .tableStyle(.inset(alternatesRowBackgrounds: true))
        .frame(minHeight: 120, maxHeight: .infinity)
        .clipShape(RoundedRectangle(cornerRadius: 8))
        .overlay { RoundedRectangle(cornerRadius: 8).stroke(.separator, lineWidth: 0.5) }
        .accessibilityLabel("Tareas de \(store.section.rawValue)")
    }
}

struct InspectorView: View {
    @EnvironmentObject var store: ResourceStore
    let row: ResourceRow
    let action: () -> Void
    var inspected: ProcessRecord? { store.detail.flatMap { $0.pid == row.pid && $0.start == row.start ? $0 : nil } }
    var displayedCPU: Double { inspected.map { $0.tree_cpu ?? $0.cpu } ?? row.cpu }
    var displayedMemory: Int64 { inspected.map { $0.tree_rss_bytes ?? $0.rss_bytes } ?? row.memory }
    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 19) {
                Image(systemName: row.section.symbol).font(.system(size: 30, weight: .light)).foregroundStyle(Color.accentColor).padding(.top, 8)
                VStack(alignment: .leading, spacing: 5) {
                    Text(row.title).font(.system(size: 19, weight: .semibold)).textSelection(.enabled)
                    Text(row.subtitle.isEmpty ? row.status : row.subtitle).font(.system(size: 12)).foregroundStyle(.secondary).textSelection(.enabled)
                }
                OriginView(origin: inspected?.origin ?? row.process?.origin, fallback: inspected?.cwd ?? row.cwd)
                Divider()
                VStack(spacing: 13) {
                    StateLabel(presentation: store.rowPresentation(row))
                        .font(.system(size: 12)).frame(maxWidth: .infinity, alignment: .leading)
                    if row.hasPID { DetailLine(title: "PID", value: String(row.pid)) }
                    DetailLine(title: "CPU", value: row.hasProcessMetrics ? Format.percent(displayedCPU) : "—")
                    DetailLine(title: "RAM residente", value: row.hasProcessMetrics ? Format.residentMemory(displayedMemory) : "—")
                    DetailLine(title: "Antigüedad", value: row.age)
                }
                if row.hasProcessMetrics { CPUExplanationView(cpu: displayedCPU, cores: store.snapshot?.system.cores ?? 1) }
                if row.process?.provider != nil || row.section == .overview || row.section == .processes {
                    AgentDetailView(row: row).id(row.id)
                }
                if row.section == .diagnostics {
                    Label(row.deviceID.isEmpty ? "Servicio de macOS. No se finaliza desde Recursos." : "Este servicio pertenece al simulador indicado. Al apagarlo se cierran sus apps y servicios.", systemImage: "info.circle")
                        .font(.system(size: 12)).foregroundStyle(.secondary)
                }
                if row.activeTest {
                    Label("Maestro está activo. Espera a que termine antes de apagar.", systemImage: "testtube.2").font(.system(size: 12)).foregroundStyle(.orange)
                }
                if !row.cwd.isEmpty {
                    VStack(alignment: .leading, spacing: 7) {
                        Text("Proyecto").font(.system(size: 12, weight: .medium)).foregroundStyle(.secondary)
                        Text(row.cwd).font(.system(size: 12)).textSelection(.enabled).fixedSize(horizontal: false, vertical: true)
                        Button("Mostrar en Finder") { store.reveal(row.cwd) }.buttonStyle(.link).font(.system(size: 12))
                    }
                }
                if !row.command.isEmpty {
                    VStack(alignment: .leading, spacing: 8) {
                        HStack { Text("Comando").font(.system(size: 12, weight: .medium)).foregroundStyle(.secondary); Spacer(); Button { store.copy(row.command) } label: { Image(systemName: "doc.on.doc") }.buttonStyle(.borderless).help("Copiar comando") }
                        Text(row.command).font(.system(size: 12, design: .monospaced)).textSelection(.enabled).fixedSize(horizontal: false, vertical: true)
                    }
                }
                if !row.sessionID.isEmpty {
                    VStack(alignment: .leading, spacing: 7) {
                        Text("Identificador de sesión").font(.system(size: 12, weight: .medium)).foregroundStyle(.secondary)
                        Text(row.sessionID).font(.system(size: 12, design: .monospaced)).textSelection(.enabled).fixedSize(horizontal: false, vertical: true)
                        if row.process?.provider == "Claude" {
                            Button("Copiar comando para reanudar") { store.copy("claude --resume " + row.sessionID) }.font(.system(size: 12))
                        }
                    }
                }
                if !row.logPath.isEmpty { Button("Abrir log") { NSWorkspace.shared.open(URL(fileURLWithPath: row.logPath)) } }
                if let title = row.actionTitle, row.actionPayload != nil {
                    Divider()
                    Button(role: .destructive, action: action) { Text(title).frame(maxWidth: .infinity) }
                        .buttonStyle(.bordered).controlSize(.large).disabled(store.actionRunning)
                }
                Spacer(minLength: 12)
            }.padding(22)
        }.background(Color(nsColor: .controlBackgroundColor))
    }
}

struct DetailLine: View {
    let title: String
    let value: String
    var body: some View {
        HStack { Text(title).foregroundStyle(.secondary); Spacer(); Text(value).monospacedDigit().textSelection(.enabled) }.font(.system(size: 13))
    }
}

struct EmptySectionView: View {
    let section: Section
    let searching: Bool
    var body: some View {
        VStack(spacing: 10) {
            Image(systemName: searching ? "magnifyingglass" : section.symbol).font(.system(size: 25, weight: .light)).foregroundStyle(.tertiary)
            Text(searching ? "Sin coincidencias" : "Sin tareas en esta sección").font(.headline)
            Text(searching ? "Prueba otro proyecto, nombre o PID." : "Las nuevas tareas aparecerán en la siguiente lectura.").font(.system(size: 13)).foregroundStyle(.secondary)
        }.padding(30).frame(maxWidth: .infinity, maxHeight: .infinity).background(Color(nsColor: .controlBackgroundColor))
    }
}

struct HistoryView: View {
    let jobs: [JobRecord]
    var body: some View {
        DisclosureGroup("Historial reciente") {
            if jobs.isEmpty {
                Text("Todavía no hay pruebas finalizadas.").font(.system(size: 13)).foregroundStyle(.secondary).padding(12)
            } else {
                ScrollView {
                    VStack(spacing: 0) {
                        ForEach(jobs.prefix(12), id: \.id) { j in
                            HStack {
                                VStack(alignment: .leading, spacing: 3) { Text(j.project).font(.system(size: 13, weight: .medium)); Text(j.id).font(.system(size: 12, design: .monospaced)).foregroundStyle(.secondary) }
                                Spacer()
                                Text(j.statusLabel).foregroundStyle(j.status == "passed" ? Color.green : Color.secondary)
                                Text(j.exit_code.map { "Salida \($0)" } ?? "—").foregroundStyle(.secondary).frame(width: 65, alignment: .trailing)
                                if let path = j.log { Button("Abrir log") { NSWorkspace.shared.open(URL(fileURLWithPath: path)) } }
                            }.font(.system(size: 12)).padding(.vertical, 9)
                            Divider()
                        }
                    }.padding(.horizontal, 12)
                }.frame(maxHeight: 165)
            }
        }.font(.system(size: 13)).foregroundStyle(.secondary)
    }
}

struct MessageBanner: View {
    let text: String
    let isError: Bool
    let action: () -> Void
    var body: some View {
        HStack(alignment: .top, spacing: 9) {
            Image(systemName: isError ? "exclamationmark.triangle" : "checkmark.circle").foregroundStyle(isError ? Color.orange : Color.green)
            Text(text).textSelection(.enabled).frame(maxWidth: .infinity, alignment: .leading)
            Button(isError ? "Reconectar" : "Cerrar", action: action)
        }.font(.system(size: 13)).padding(12).background(.quaternary.opacity(0.5), in: RoundedRectangle(cornerRadius: 8))
    }
}
