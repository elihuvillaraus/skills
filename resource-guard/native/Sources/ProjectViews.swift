import SwiftUI
extension ProjectRecord {
    var presentationTitle: String { UIFormat.pathTitle(canonical_path, fallback: name ?? "Origen desconocido") }
    var presentationSymbol: String {
        if canonical_path?.hasPrefix("/") == true { return "folder" }
        return id == "shared" ? "person.2" : "questionmark.folder"
    }
    var sortableCPU: Double { own_cpu ?? -1 }
    var sortableMemory: Int64 { rss_bytes ?? -1 }
    var sortableProcessCount: Int { process_count ?? -1 }
    func matchesProjectSearch(_ search: String) -> Bool {
        search.isEmpty || [presentationTitle, canonical_path ?? "", repository_path ?? "", name ?? "", (providers ?? []).joined(separator: " ")].contains { $0.localizedStandardContains(search) }
    }
}

struct OriginView: View {
    @EnvironmentObject var store: ResourceStore
    let origin: OriginEvidence?
    var fallback = ""
    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text(origin?.status == "known" ? UIFormat.compactPath(origin?.canonical_path ?? origin?.cwd) : origin?.label ?? (fallback.isEmpty ? "Origen desconocido" : UIFormat.compactPath(fallback)))
                .font(.callout).textSelection(.enabled).help(origin?.canonical_path ?? fallback)
            if let path = origin == nil ? (fallback.hasPrefix("/") ? fallback : nil) : origin?.finderPath {
                HStack { Button("Copiar ruta") { store.copy(path) }; Button("Mostrar en Finder") { store.reveal(path) } }.buttonStyle(.link)
            }
            if let origin {
                DisclosureGroup("Evidencia de origen") {
                    VStack(alignment: .leading, spacing: 6) {
                        if let path = origin.canonical_path { Text("Ruta completa: " + path).textSelection(.enabled) }
                        if let reason = origin.reason { Text(reason) }
                        if let source = origin.source { Text("Evidencia: " + (["cwd:lsof": "carpeta de trabajo medida", "ancestor-session": "sesión antecesora", "none": "sin evidencia", "docker-compose-label": "etiqueta de Docker Compose"][source] ?? source)) }
                        if let cwd = origin.cwd, cwd != origin.canonical_path { Text("Carpeta original: " + cwd).textSelection(.enabled) }
                        if let time = origin.observed_at { Text("Observado: " + UIFormat.date(time)) }
                    }.padding(.top, 6)
                }.font(.caption).foregroundStyle(.secondary)
            }
        }
    }
}

struct ProjectEmptyView: View {
    let title: String
    let detail: String
    var symbol = "folder"
    var body: some View {
        VStack(spacing: 10) {
            Image(systemName: symbol).font(.system(size: 25, weight: .light)).foregroundStyle(.secondary)
            Text(title).font(.headline)
            Text(detail).font(.callout).foregroundStyle(.secondary).multilineTextAlignment(.center)
        }.padding(24).frame(maxWidth: .infinity, maxHeight: .infinity)
    }
}

struct ProjectsView: View {
    @EnvironmentObject var store: ResourceStore
    @State private var sortOrder = [KeyPathComparator(\ProjectRecord.sortableCPU, order: .reverse)]
    private var projects: [ProjectRecord] { (store.snapshot?.projects ?? []).filter { $0.matchesProjectSearch(store.search) } }
    private var selected: ProjectRecord? { store.snapshot?.projects?.first { $0.id == store.selectedProjectID } }
    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            HStack {
                Text("Proyectos").font(.headline)
                Spacer()
                Text("\(projects.count) visibles").font(.callout).foregroundStyle(.secondary)
            }
            if store.snapshot?.projects == nil {
                ProjectEmptyView(title: "Proyectos no disponibles", detail: "La siguiente lectura mostrará los orígenes que pueda identificar el motor.")
            } else if let project = selected {
                GeometryReader { geometry in
                    VSplitView {
                        projectTable.frame(minHeight: 150, idealHeight: geometry.size.height * 0.45, maxHeight: .infinity)
                        VStack(alignment: .leading, spacing: 10) {
                            HStack {
                                Label(project.presentationTitle, systemImage: project.presentationSymbol).font(.headline).lineLimit(1).help(project.canonical_path ?? project.name ?? project.id)
                                Spacer()
                                Text("\(project.process_count ?? 0) procesos").font(.callout).foregroundStyle(.secondary)
                            }
                            ResourceTable(rows: store.rows)
                                .overlay {
                                    if store.rows.isEmpty {
                                        ProjectEmptyView(title: store.search.isEmpty ? "Sin procesos en esta lectura" : "Sin procesos coincidentes", detail: store.search.isEmpty ? "Los miembros del proyecto aparecerán en la siguiente lectura." : "Prueba otro nombre, ruta o PID.", symbol: store.search.isEmpty ? "app" : "magnifyingglass")
                                            .background(Color(nsColor: .controlBackgroundColor))
                                    }
                                }
                        }.padding(.top, 12).frame(minHeight: 180, idealHeight: geometry.size.height * 0.55, maxHeight: .infinity)
                    }
                }
            } else {
                projectTable
                Text("Selecciona un proyecto para comparar sus procesos y revisar el origen.").font(.callout).foregroundStyle(.secondary)
            }
            OriginCoverageView()
        }
    }
    private var projectTable: some View {
        Table(projects.sorted(using: sortOrder), selection: $store.selectedProjectID, sortOrder: $sortOrder) {
            TableColumn("Proyecto / carpeta", value: \.presentationTitle) { project in
                HStack(spacing: 9) {
                    Image(systemName: project.presentationSymbol).foregroundStyle(.secondary).frame(width: 20)
                    VStack(alignment: .leading, spacing: 3) {
                        Text(project.presentationTitle).font(.system(size: 13, weight: .medium)).lineLimit(1)
                        Text(project.canonical_path.map { UIFormat.compactPath($0) } ?? project.name ?? "Origen desconocido")
                            .font(.system(size: 12)).foregroundStyle(.secondary).lineLimit(1).truncationMode(.middle)
                    }.padding(.vertical, 4)
                }.help(project.canonical_path ?? project.name ?? project.id)
                .contextMenu {
                    Button("Copiar nombre") { store.copy(project.presentationTitle) }
                    if let path = project.canonical_path, path.hasPrefix("/") {
                        Button("Copiar ruta completa") { store.copy(path) }
                        Button("Mostrar en Finder") { store.reveal(path) }
                    }
                }
            }.width(min: 140, ideal: 240)
            TableColumn("CPU Mac", value: \.sortableCPU) { project in
                Text(project.own_cpu.map { Format.percent($0 / Double(max(1, store.snapshot?.system.cores ?? 1))) } ?? "—")
                    .monospacedDigit().frame(maxWidth: .infinity, alignment: .trailing)
            }.width(min: 80, ideal: 90, max: 105)
            TableColumn("RAM RSS", value: \.sortableMemory) { project in
                Text(project.rss_bytes.map(Format.residentMemory) ?? "—").monospacedDigit().frame(maxWidth: .infinity, alignment: .trailing)
            }.width(min: 75, ideal: 85, max: 105)
            TableColumn("Procesos", value: \.sortableProcessCount) { project in
                Text(project.process_count.map { String($0) } ?? "—").monospacedDigit().frame(maxWidth: .infinity, alignment: .trailing)
            }.width(min: 65, ideal: 70, max: 85)
        }
        .tableStyle(.inset(alternatesRowBackgrounds: true))
        .clipShape(RoundedRectangle(cornerRadius: 8))
        .overlay { RoundedRectangle(cornerRadius: 8).stroke(.separator, lineWidth: 0.5) }
        .overlay {
            if projects.isEmpty {
                ProjectEmptyView(title: store.search.isEmpty ? "Sin proyectos en esta lectura" : "Sin coincidencias", detail: store.search.isEmpty ? "Los proyectos aparecen al identificar el origen de los procesos." : "Prueba otro nombre o ruta de proyecto.", symbol: store.search.isEmpty ? "folder" : "magnifyingglass")
                    .background(Color(nsColor: .controlBackgroundColor)).clipShape(RoundedRectangle(cornerRadius: 8))
            }
        }
        .accessibilityLabel("Proyectos, CPU del equipo, RAM residente y procesos")
    }
}

struct ProjectInspectorView: View {
    @EnvironmentObject var store: ResourceStore
    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 18) {
                if let project = store.snapshot?.projects?.first(where: { $0.id == store.selectedProjectID }) {
                    Label(project.presentationTitle, systemImage: project.presentationSymbol).font(.title3).textSelection(.enabled)
                    OriginView(origin: nil, fallback: project.canonical_path ?? project.name ?? "Origen desconocido")
                    Divider()
                    DetailLine(title: "CPU equipo", value: project.own_cpu.map { Format.percent($0 / Double(max(1, store.snapshot?.system.cores ?? 1))) } ?? "—")
                    DetailLine(title: "Núcleos equivalentes", value: project.core_equivalents.map { Format.number($0) } ?? "—")
                    DetailLine(title: "RAM residente", value: project.rss_bytes.map(Format.residentMemory) ?? "—")
                    DetailLine(title: "Procesos medidos", value: "\(project.measured_count ?? 0) de \(project.process_count ?? 0)")
                    if !(project.providers ?? []).isEmpty { Text((project.providers ?? []).joined(separator: " · ")).font(.callout) }
                    DisclosureGroup("Medición y limitaciones") {
                        VStack(alignment: .leading, spacing: 8) {
                            if let path = project.canonical_path { Text("Ruta completa: " + path).textSelection(.enabled) }
                            Text("CPU propia de los procesos, expresada como capacidad del equipo. RSS suma residentes; puede duplicar páginas compartidas.")
                            if project.intervals_equal == false { Text("Ventanas de medición distintas; suma parcial.") }
                            ForEach(project.limitations ?? [], id: \.self) { Text($0) }
                            if let start = project.interval_start { Text("Inicio del intervalo: " + UIFormat.date(start)) }
                            if let end = project.interval_end { Text("Fin del intervalo: " + UIFormat.date(end)) }
                            if let path = project.repository_path { Text("Repositorio: " + path).textSelection(.enabled) }
                            Text("Identificador: " + project.id).textSelection(.enabled)
                        }.padding(.top, 8).textSelection(.enabled)
                    }.font(.callout).foregroundStyle(.secondary)
                } else {
                    ProjectEmptyView(title: "Selecciona un proyecto", detail: "Revisa su carpeta, medición y procesos desde la tabla.")
                }
            }.padding(22)
        }.background(Color(nsColor: .controlBackgroundColor))
    }
}
struct AlertsView: View {
    @EnvironmentObject var store: ResourceStore
    @State private var settingsPresented = false
    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            if let warning = store.snapshot?.alert_preferences_warning { Label(warning, systemImage: "exclamationmark.triangle").font(.callout).foregroundStyle(.secondary).textSelection(.enabled) }
            HStack { Text("Avisos").font(.headline); Spacer(); Button("Preferencias…") { settingsPresented = true } }
            if let alerts = store.snapshot?.alerts {
                List(selection: $store.selectedAlertID) {
                    ForEach(alerts) { alert in
                        HStack(alignment: .top, spacing: 10) {
                            Image(systemName: alert.kind == "age" ? "clock" : "waveform.path.ecg").foregroundStyle(.secondary).frame(width: 20)
                            VStack(alignment: .leading, spacing: 4) {
                                Text(alert.title ?? "Revisar evidencia").font(.system(size: 13, weight: .medium))
                                Text(alert.subjectDescription(process: alert.subjectProcess(in: store.snapshot?.processes ?? [])))
                                    .font(.system(size: 12)).foregroundStyle(.secondary).lineLimit(2)
                                    .help(alert.subjectDescription(process: alert.subjectProcess(in: store.snapshot?.processes ?? [])))
                            }
                            Spacer(minLength: 8)
                            Text(UIFormat.date(alert.measured_at)).font(.system(size: 12)).foregroundStyle(.secondary).monospacedDigit()
                        }.padding(.vertical, 5).tag(alert.id)
                    }
                }
                .listStyle(.inset(alternatesRowBackgrounds: true))
                .clipShape(RoundedRectangle(cornerRadius: 8))
                .overlay { RoundedRectangle(cornerRadius: 8).stroke(.separator, lineWidth: 0.5) }
                .overlay {
                    if alerts.isEmpty { ProjectEmptyView(title: "Sin avisos que revisar", detail: "Los nuevos episodios aparecerán durante la observación visible.", symbol: "checkmark.circle").background(Color(nsColor: .controlBackgroundColor)).clipShape(RoundedRectangle(cornerRadius: 8)) }
                }
            } else {
                ProjectEmptyView(title: "Alertas no disponibles", detail: "La siguiente lectura mostrará los episodios observados.", symbol: "bell")
            }
            Text("Observación mientras Recursos está visible. La antigüedad no demuestra inactividad; CPU baja no demuestra abandono.").font(.callout).foregroundStyle(.secondary)
        }.sheet(isPresented: $settingsPresented) { AlertSettingsView(settings: store.snapshot?.alert_settings ?? AlertSettings()).environmentObject(store) }
    }
}
struct AlertInspectorView: View {
    @EnvironmentObject var store: ResourceStore
    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 18) {
                if let alert = store.snapshot?.alerts?.first(where: { $0.id == store.selectedAlertID }) {
                    Label(alert.title ?? "Revisar evidencia", systemImage: alert.kind == "age" ? "clock" : "waveform.path.ecg").font(.title3)
                    Text(alert.subjectDescription(process: alert.subjectProcess(in: store.snapshot?.processes ?? []))).font(.callout).textSelection(.enabled)
                    if let process = alert.subjectProcess(in: store.snapshot?.processes ?? []) {
                        OriginView(origin: process.origin, fallback: process.cwd ?? "")
                        DetailLine(title: "Antigüedad actual", value: process.age)
                        if let start = process.start { DetailLine(title: "Inicio del proceso", value: UIFormat.date(start)) }
                    }
                    Divider()
                    VStack(alignment: .leading, spacing: 8) {
                        Text("Evidencia").font(.headline)
                        ForEach(alert.evidence ?? [], id: \.self) { Text($0).textSelection(.enabled) }
                        DetailLine(title: "Cobertura", value: ["continuous": "continua", "partial": "parcial", "age_only": "solo antigüedad"][alert.coverage ?? ""] ?? "no disponible")
                        DetailLine(title: "Tiempo observado", value: UIFormat.duration(alert.observed_seconds))
                        DetailLine(title: "Lectura", value: UIFormat.date(alert.measured_at))
                        DetailLine(title: "Confianza", value: alert.confidence == "observed" ? "observada" : "posible")
                    }.font(.callout)
                    Text("La antigüedad no demuestra inactividad. CPU baja y antigüedad no prueban abandono; una sesión en espera puede ser legítima.").font(.callout).foregroundStyle(.secondary)
                    Divider()
                    VStack(alignment: .leading, spacing: 10) {
                        if alert.review_action == "docker_detail" { Button("Revisar Docker") { store.section = .docker } }
                        if alert.identity != nil { Button("Revisar proceso") { store.reviewAlert(alert) } }
                        Button("Reconocer episodio") { Task { await store.suppressAlert(alert) } }
                        Menu("Posponer aviso") {
                            Button("Posponer 1 hora") { Task { await store.suppressAlert(alert, seconds: 3600) } }
                            Button("Posponer 24 horas") { Task { await store.suppressAlert(alert, seconds: 86400) } }
                        }
                    }.buttonStyle(.bordered).controlSize(.regular)
                } else {
                    ProjectEmptyView(title: "Selecciona un aviso", detail: "Revisa su evidencia, reconoce el episodio o pospón su revisión.", symbol: "bell")
                }
            }.padding(22)
        }.background(Color(nsColor: .controlBackgroundColor))
    }
}
struct AlertSettingsView: View {
    @EnvironmentObject var store: ResourceStore
    @Environment(\.dismiss) var dismiss
    @State var settings: AlertSettings
    var body: some View {
        VStack(alignment: .leading, spacing: 18) {
            Text("Preferencias de alertas").font(.title2)
            if let warning = store.snapshot?.alert_preferences_warning { Label(warning, systemImage: "exclamationmark.triangle").font(.callout).foregroundStyle(.secondary).textSelection(.enabled) }
            Form {
                Toggle("Activar avisos", isOn: $settings.enabled)
                TextField("Antigüedad (segundos)", value: $settings.age_seconds, format: .number)
                TextField("CPU propia inferior a (%)", value: $settings.low_cpu_percent, format: .number)
                TextField("Duración observada (segundos)", value: $settings.low_cpu_seconds, format: .number)
                TextField("Hueco máximo (segundos)", value: $settings.max_gap_seconds, format: .number)
            }
            if let error = store.error { Text(error).foregroundStyle(.red).font(.caption) }
            Text("Solo mientras Recursos está visible. Guardar no recupera observación anterior.").font(.caption).foregroundStyle(.secondary)
            HStack { Button("Cancelar") { dismiss() }; Spacer(); Button("Guardar") { Task { await store.saveAlertSettings(settings); if store.error == nil { dismiss() } } }.keyboardShortcut(.defaultAction) }
        }.padding(24).frame(width: 430)
    }
}
struct OriginCoverageView: View {
    @EnvironmentObject var store: ResourceStore
    var body: some View {
        if let coverage = store.snapshot?.origin_coverage {
            DisclosureGroup("Cobertura de origen · \(coverage.known_count ?? 0) conocidos · \(coverage.unknown_count ?? 0) desconocidos") {
                VStack(alignment: .leading, spacing: 6) {
                    Text("\(coverage.queried_count ?? 0) consultados · \(coverage.cached_count ?? 0) en caché · límite \(coverage.max_identities ?? 256)")
                    if let pending = coverage.queued_count ?? coverage.pending_count { Text("En espera: \(pending)") }
                    if let time = coverage.measured_at { Text("Lectura: " + UIFormat.date(time)) }
                    if coverage.truncated == true { Text("Cobertura de origen truncada; las identidades restantes siguen visibles sin atribución.") }
                }.padding(.top, 6).textSelection(.enabled)
            }.font(.callout).foregroundStyle(.secondary)
        }
    }
}
