import AppKit
import Charts
import Combine
import SwiftUI

@MainActor
private struct SectionSearchModifier: ViewModifier {
    @EnvironmentObject var store: ResourceStore
    private var query: Binding<String> {
        Binding(get: {
            if store.section == .docker { return store.docker.search }
            if store.section == .storage { return store.storage.search }
            return store.search
        }, set: { value in
            if store.section == .docker { store.docker.search = value }
            else if store.section == .storage { store.storage.search = value }
            else { store.search = value }
        })
    }
    func body(content: Content) -> some View {
        if store.section == .hardware { content }
        else { content.searchable(text: query, placement: .toolbar, prompt: store.section == .docker ? "Buscar contenedor o proyecto" : store.section == .storage ? "Buscar nombre o ruta" : "Buscar tarea, proyecto o PID") }
    }
}

@MainActor
private struct DockerOperationNotice: View {
    @ObservedObject var docker: DockerStore
    let openDocker: () -> Void
    var body: some View {
        if docker.recoveryPending || docker.operation?.active == true || docker.operation?.reinspection_required == true {
            HStack(spacing: 12) {
                Label(docker.recoveryPending ? "Docker: resultado pendiente de recuperar" : docker.operation?.active == true ? "Docker: operación en curso" : "Docker: resultado que requiere revisión", systemImage: docker.operation?.active == true ? "shippingbox" : "exclamationmark.triangle")
                    .font(.callout)
                Spacer(minLength: 8)
                if docker.recoveryPending {
                    Button("Recuperar resultado") { Task { await docker.recoverExecution() } }.disabled(docker.executing)
                }
                Button("Ver Docker", action: openDocker)
            }.padding(10).background(.quaternary.opacity(0.25), in: RoundedRectangle(cornerRadius: 8))
        }
    }
}

struct MainView: View {
    @EnvironmentObject var store: ResourceStore
    @State private var confirmAction: ResourceRow?
    @State private var columnVisibility: NavigationSplitViewVisibility = .all
    @State private var collapsedForInspector = false

    var body: some View {
        GeometryReader { bounds in
        NavigationSplitView(columnVisibility: $columnVisibility) {
            SidebarView()
                .navigationSplitViewColumnWidth(min: 180, ideal: 200, max: 230)
        } detail: {
            VStack(spacing: 0) {
                content(availableHeight: bounds.size.height)
                footer
            }
            .frame(height: bounds.size.height, alignment: .top)
            .navigationTitle(store.section.rawValue)
            .modifier(SectionSearchModifier())
            .toolbar {
                ToolbarItemGroup(placement: .primaryAction) {
                    Button("Optimizar…", systemImage: "slider.horizontal.3") { store.showOptimization = true }.disabled(store.snapshot == nil || store.actionRunning || store.section == .storage)
                    Button { Task { if store.section == .storage { await store.storage.refreshVolumes() } else { await store.refresh(force: true) } } } label: { Image(systemName: "arrow.clockwise") }
                        .help("Actualizar · ⌘R").accessibilityLabel("Actualizar").disabled(store.refreshing)
                    Button { store.paused.toggle() } label: { Image(systemName: store.paused ? "play" : "pause") }
                        .help(store.paused ? "Reanudar lecturas" : "Pausar lecturas").accessibilityLabel(store.paused ? "Reanudar lecturas" : "Pausar lecturas")
                    Button { store.showInspector.toggle() } label: { Image(systemName: "sidebar.right") }
                        .help("Mostrar u ocultar el inspector").accessibilityLabel("Mostrar u ocultar el inspector")
                        .disabled(!InspectorPolicy.supports(store.section))
                }
            }
        }
        .navigationSplitViewStyle(.balanced)
        .frame(width: bounds.size.width, height: bounds.size.height)
        }
        .inspector(isPresented: Binding(get: { store.showInspector && InspectorPolicy.supports(store.section) }, set: { if InspectorPolicy.supports(store.section) { store.showInspector = $0 } })) {
            if store.section == .storage {
                StorageInspectorView(storage: store.storage)
            } else if store.section == .docker {
                DockerInspectorView(docker: store.docker)
            } else if store.section == .alerts {
                AlertInspectorView()
            } else if let row = store.selected {
                InspectorView(row: row) { confirmAction = row }
            } else if store.section == .projects {
                ProjectInspectorView()
            } else {
                ContentUnavailableView("Selecciona una tarea", systemImage: "cursorarrow.click", description: Text("Su carpeta, consumo y acciones aparecerán aquí."))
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
        .onChange(of: store.section) { _, section in
            store.search = ""
            if section != .processes { store.selectedID = nil }
            switch section {
            case .docker: store.showInspector = store.docker.selectedID != nil
            case .storage: store.showInspector = store.storage.inspectedID != nil
            case .projects: store.showInspector = store.selectedProjectID != nil
            case .alerts: store.showInspector = store.selectedAlertID != nil
            default: store.showInspector = store.selectedID != nil && InspectorPolicy.supports(section)
            }
            adaptSidebar()
        }
        .onChange(of: store.showInspector) { _, _ in adaptSidebar() }
        .onChange(of: store.selectedID) { _, value in
            store.selectedMemberIdentity = store.selected.map { ProcessIdentity(pid: $0.pid, start: $0.start) }
            if value != nil { store.showInspector = true }
        }
        .onChange(of: store.selectedProjectID) { _, value in if value != nil { store.showInspector = true } }
        .onChange(of: store.selectedAlertID) { _, value in if value != nil { store.showInspector = true } }
        .task {
            await store.start()
            #if DEBUG
            await CaptureCoordinator.run(store: store)
            #endif
        }
        .onReceive(NotificationCenter.default.publisher(for: NSWindow.didChangeOcclusionStateNotification)) { _ in store.updateObservation() }
        .onReceive(NotificationCenter.default.publisher(for: NSWindow.didMiniaturizeNotification)) { _ in store.updateObservation() }
        .onReceive(NotificationCenter.default.publisher(for: NSWindow.didResizeNotification)) { _ in adaptSidebar() }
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

    private func adaptSidebar() {
        guard let window = NSApp.windows.first(where: { $0.isVisible && $0.frame.width >= 900 }) else { return }
        if window.frame.width < 1100 && store.showInspector && InspectorPolicy.supports(store.section) {
            if columnVisibility != .detailOnly { columnVisibility = .detailOnly; collapsedForInspector = true }
        } else if collapsedForInspector {
            columnVisibility = .all; collapsedForInspector = false
        }
    }

    private func content(availableHeight: CGFloat) -> some View {
        VStack(alignment: .leading, spacing: 14) {
            if store.section != .docker {
                DockerOperationNotice(docker: store.docker) { store.section = .docker }
            }
            if let error = store.error {
                MessageBanner(text: error, isError: true) { Task { await store.refresh(force: true) } }
            } else if let message = store.message {
                MessageBanner(text: message, isError: false) { store.message = nil }
            }
            HStack(alignment: .top) {
                VStack(alignment: .leading, spacing: 6) {
                    Text(store.section.title).font(.system(size: 21, weight: .semibold)).tracking(-0.35)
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
                    }.frame(height: min(330, max(220, availableHeight - 370)))
                }
                if store.section == .storage {
                    StorageView(storage: store.storage, onInspect: { store.showInspector = true })
                } else if store.section == .projects {
                    ProjectsView()
                } else if store.section == .alerts {
                    AlertsView()
                } else if store.section == .docker {
                    DockerWorkspaceView(docker: store.docker)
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
        .padding(18)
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
            Text(InspectorPolicy.footer(store.section)).lineLimit(1)
        }
        .font(.system(size: 11)).foregroundStyle(.secondary)
        .padding(.horizontal, 18).padding(.vertical, 8)
        .background(.bar)
        .overlay(alignment: .top) { Divider() }
    }
}

struct SidebarView: View {
    @EnvironmentObject var store: ResourceStore
    var body: some View {
        List(selection: $store.section) {
            group("Este Mac", [.overview, .hardware, .storage])
            group("Trabajo", [.projects, .agents, .claude, .tests, .browsers])
            group("Revisión", [.alerts, .docker, .simulators, .diagnostics, .processes])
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
    private func group(_ title: String, _ sections: [Section]) -> some View {
        SwiftUI.Section(title) {
            ForEach(sections) { section in
                HStack {
                    Label(section.rawValue, systemImage: section.symbol)
                    Spacer(minLength: 4)
                    if section != .overview, section != .storage, section != .hardware, let count = store.snapshot?.count(section) {
                        Text("\(count)").font(.system(size: 11)).monospacedDigit().foregroundStyle(.secondary)
                    }
                }.tag(section).padding(.vertical, 2)
            }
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
            Text(value).font(.system(size: 23, weight: .semibold)).monospacedDigit().tracking(-0.4).foregroundStyle(tint).lineLimit(1).minimumScaleFactor(0.8)
            Text(detail).font(.system(size: 12)).foregroundStyle(.secondary).lineLimit(2)
        }.frame(maxWidth: .infinity, alignment: .leading)
    }
}

struct MetricsStrip: View {
    let system: SystemState
    var body: some View {
        ViewThatFits(in: .horizontal) {
            HStack(alignment: .top, spacing: 18) { ForEach(0..<4, id: \.self) { metrics[$0] } }.frame(minWidth: 620)
            Grid(alignment: .leading, horizontalSpacing: 24, verticalSpacing: 14) {
                GridRow { metrics[0]; metrics[1] }
                GridRow { metrics[2]; metrics[3] }
            }
        }.padding(.bottom, 14).overlay(alignment: .bottom) { Divider() }
    }
    private var metrics: [MetricView] {
        [MetricView(title: "CPU del equipo", value: system.cpu_percent.map(Format.percent) ?? "—", detail: system.cpu_percent.map { Format.number($0 * Double(system.cores) / 100, decimals: 2) + " de \(system.cores) núcleos eq." } ?? "\(system.cores) núcleos", tint: .accentColor),
         MetricView(title: system.memory == nil ? "RAM ocupada" : "RAM en uso", value: system.memory == nil ? Format.memory(system.used_bytes) : system.memory?.used_bytes.map(Format.memory) ?? "—", detail: "De \(Format.memory(system.total_bytes)) · " + (system.memory == nil ? "incluye caché" : "sin caché reutilizable")),
         MetricView(title: "Swap usado", value: system.memory == nil ? Format.memory(system.swap_bytes) : system.memory?.swap_bytes.map(Format.memory) ?? "—", detail: (system.memory == nil ? Format.memory(system.compressed_bytes) : system.memory?.compressed_bytes.map(Format.memory) ?? "—") + " comprimidos"),
         MetricView(title: "Carga de 1 minuto", value: system.load.first.map { Format.number($0) } ?? "—", detail: "Referencia: \(system.cores) núcleos")]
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
                        Text(row.process == nil ? row.subtitle : row.process?.origin?.status == "known" ? UIFormat.compactPath(row.process?.origin?.canonical_path ?? row.process?.origin?.cwd) : row.process?.origin?.label ?? (row.cwd.isEmpty ? "Origen desconocido" : UIFormat.compactPath(row.cwd))).help([row.process?.origin?.canonical_path ?? row.cwd, row.process?.origin?.cwd ?? "", row.process?.origin?.observed_at.map { Date(timeIntervalSince1970: $0).formatted() } ?? "", row.process?.origin?.reason ?? ""].joined(separator: " · ")).font(.system(size: 12)).foregroundStyle(.secondary).lineLimit(1).truncationMode(.middle)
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
                StateLabel(presentation: store.rowPresentation(row), compact: true).font(.system(size: 12)).lineLimit(1)
            }.width(min: 88, ideal: 115, max: 145)
            TableColumn("CPU Mac", value: \.cpu) { row in
                VStack(alignment: .trailing, spacing: 3) {
                    Text(row.hasProcessMetrics ? (row.process?.cpu_status == "fallback" ? "≈ " : "") + Format.number(CPUCapacity.percent(row.cpu, cores: store.snapshot?.system.cores ?? 1), decimals: 2) + "%" : "—").font(.system(size: 13)).monospacedDigit()
                    if row.hasProcessMetrics { Text(Format.number(CPUCapacity.equivalents(row.cpu), decimals: 2) + " núcl.").font(.system(size: 10)).foregroundStyle(.secondary) }
                }.help("\(Format.percent(row.cpu)) al sumar núcleos; 100% equivale a un núcleo. Consulta el inspector para separar CPU propia y de hijos.").frame(maxWidth: .infinity, alignment: .trailing)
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
                    DetailLine(title: inspected?.tree_cpu == nil ? "CPU del equipo" : "CPU equipo · con hijos", value: row.hasProcessMetrics ? Format.percent(CPUCapacity.percent(displayedCPU, cores: store.snapshot?.system.cores ?? 1)) : "—")
                    DetailLine(title: inspected?.tree_rss_bytes == nil ? "RAM residente" : "RAM con hijos", value: row.hasProcessMetrics ? Format.residentMemory(displayedMemory) : "—")
                    DetailLine(title: "Antigüedad", value: row.age)
                    if let date = store.detailTimestamp, inspected != nil {
                        Text("Detalle: " + date.formatted(date: .omitted, time: .standard) + " · medición independiente de la tabla")
                            .font(.caption).foregroundStyle(.secondary).frame(maxWidth: .infinity, alignment: .leading)
                    }
                }
                if row.hasProcessMetrics {
                    DisclosureGroup("Equivalencia de CPU") { CPUExplanationView(cpu: displayedCPU, cores: store.snapshot?.system.cores ?? 1).padding(.top, 8) }.font(.callout)
                }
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
                if !row.cwd.isEmpty && row.process?.origin == nil {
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
        HStack(alignment: .firstTextBaseline, spacing: 12) { Text(title).foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true); Spacer(minLength: 4); Text(value).monospacedDigit().textSelection(.enabled).multilineTextAlignment(.trailing) }.font(.system(size: 13))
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
