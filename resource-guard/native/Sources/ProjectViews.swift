import SwiftUI
struct OriginView: View {
    @EnvironmentObject var store: ResourceStore
    let origin: OriginEvidence?
    var fallback = ""
    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            Text(origin?.label ?? (fallback.isEmpty ? "Origen desconocido" : fallback)).font(.callout).textSelection(.enabled).help(origin?.canonical_path ?? fallback)
            if let reason = origin?.reason { Text(reason).font(.caption).foregroundStyle(.secondary) }
            if let source = origin?.source { Text("Evidencia: " + (["cwd:lsof": "carpeta de trabajo medida", "ancestor-session": "sesión antecesora", "none": "sin evidencia", "docker-compose-label": "etiqueta de Docker Compose"][source] ?? source)).font(.caption).foregroundStyle(.secondary) }
            if let cwd = origin?.cwd, cwd != origin?.canonical_path { Text("Carpeta original: " + cwd).font(.caption).textSelection(.enabled) }
            if let time = origin?.observed_at { Text("Observado: " + Date(timeIntervalSince1970: time).formatted()).font(.caption).foregroundStyle(.secondary) }
            if let path = origin == nil ? (fallback.hasPrefix("/") ? fallback : nil) : origin?.finderPath {
                HStack { Button("Copiar ruta") { store.copy(path) }; Button("Mostrar en Finder") { store.reveal(path) } }.buttonStyle(.link)
            }
        }
    }
}
struct ProjectsView: View {
    @EnvironmentObject var store: ResourceStore
    var body: some View {
        VStack(alignment: .leading) {
            if let projects = store.snapshot?.projects {
                if projects.isEmpty { Text("Sin proyectos en esta lectura.").foregroundStyle(.secondary) }
                List(selection: $store.selectedProjectID) {
                    ForEach(projects.filter { store.search.isEmpty || ($0.canonical_path ?? $0.name ?? "").localizedStandardContains(store.search) }) { project in
                        VStack(alignment: .leading, spacing: 5) {
                            Text(project.canonical_path ?? project.name ?? project.id).lineLimit(1).truncationMode(.middle).help(project.canonical_path ?? project.id)
                            Text((project.own_cpu.map { Format.percent($0 / Double(max(1, store.snapshot?.system.cores ?? 1))) + " del equipo · " + Format.number($0 / 100) + " núcleos eq." } ?? "CPU —") + " · \(project.measured_count ?? 0)/\(project.process_count ?? 0) medidos · " + Format.residentMemory(project.rss_bytes ?? 0) + " RSS").font(.caption).foregroundStyle(.secondary)
                        }.tag(project.id)
                    }
                }.frame(minHeight: 110, maxHeight: 190)
                if let project = projects.first(where: { $0.id == store.selectedProjectID }) {
                    OriginView(origin: nil, fallback: project.canonical_path ?? "")
                    Text((project.providers ?? []).joined(separator: " · ")).font(.caption)
                    Text("CPU propia · " + (project.core_equivalents.map { Format.number($0) + " núcleos equivalentes" } ?? "sin intervalo medido") + ". RSS suma residentes; puede duplicar páginas compartidas.").font(.caption).foregroundStyle(.secondary)
                    if project.intervals_equal == false { Text("Ventanas de medición distintas; suma parcial.").font(.caption).foregroundStyle(.secondary) }
                    ForEach(project.limitations ?? [], id: \.self) { Text($0).font(.caption).foregroundStyle(.secondary) }
                    ResourceTable(rows: store.rows)
                } else { Text("Selecciona un proyecto para revisar sus procesos.").foregroundStyle(.secondary); Spacer() }
            } else { Text("Proyectos no disponibles en esta lectura."); Spacer() }
            OriginCoverageView()
        }
    }
}
struct AlertsView: View {
    @EnvironmentObject var store: ResourceStore
    @State private var settingsPresented = false
    var body: some View {
        VStack(alignment: .leading) {
            if let warning = store.snapshot?.alert_preferences_warning { Label(warning, systemImage: "exclamationmark.triangle").font(.callout).foregroundStyle(.secondary).textSelection(.enabled) }
            HStack { Text("Mientras Recursos está visible").font(.caption).foregroundStyle(.secondary); Spacer(); Button("Preferencias…") { settingsPresented = true } }
            if let alerts = store.snapshot?.alerts {
                if alerts.isEmpty { Text("Sin avisos que revisar en esta lectura.").foregroundStyle(.secondary) }
                List(selection: $store.selectedAlertID) {
                    ForEach(alerts) { alert in
                        VStack(alignment: .leading, spacing: 6) {
                            Text(alert.title ?? "Revisar evidencia")
                            Text(alert.subjectDescription(process: alert.subjectProcess(in: store.snapshot?.processes ?? []))).font(.caption).lineLimit(2).help(alert.subjectDescription(process: alert.subjectProcess(in: store.snapshot?.processes ?? [])))
                            Text(alert.kind == "age" ? "Antigüedad; no demuestra inactividad" : "Evidencia observada; no demuestra abandono").font(.caption).foregroundStyle(.secondary)
                            if let time = alert.measured_at { Text(Date(timeIntervalSince1970: time), style: .time).font(.caption).foregroundStyle(.secondary) }
                        }.tag(alert.id)
                    }
                }
            } else { Text("Alertas no disponibles en esta lectura."); Spacer() }
        }.sheet(isPresented: $settingsPresented) { AlertSettingsView(settings: store.snapshot?.alert_settings ?? AlertSettings()).environmentObject(store) }
    }
}
struct AlertInspectorView: View {
    @EnvironmentObject var store: ResourceStore
    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 14) {
                if let alert = store.snapshot?.alerts?.first(where: { $0.id == store.selectedAlertID }) {
                    Text(alert.title ?? "Revisar evidencia").font(.title3)
                    Text(alert.subjectDescription(process: alert.subjectProcess(in: store.snapshot?.processes ?? []))).font(.callout).textSelection(.enabled)
                    if let process = alert.subjectProcess(in: store.snapshot?.processes ?? []) {
                        OriginView(origin: process.origin, fallback: process.cwd ?? "")
                        Text("Antigüedad actual: " + process.age).font(.caption)
                        if let start = process.start { Text("Inicio del proceso: " + start).font(.caption).textSelection(.enabled) }
                    }
                    ForEach(alert.evidence ?? [], id: \.self) { Text($0).textSelection(.enabled) }
                    Text("Cobertura: " + (["continuous": "continua", "partial": "parcial", "age_only": "solo antigüedad"][alert.coverage ?? ""] ?? "no disponible") + " · " + Format.duration(alert.observed_seconds ?? 0)).font(.caption).foregroundStyle(.secondary)
                    if let time = alert.measured_at { Text("Lectura: " + Date(timeIntervalSince1970: time).formatted()).font(.caption) }
                    Text("CPU baja y antigüedad no prueban abandono. Una sesión en espera puede ser legítima.").font(.caption).foregroundStyle(.secondary)
                    Text("Confianza: " + (alert.confidence == "observed" ? "observada" : "posible")).font(.caption)
                    if alert.review_action == "docker_detail" { Button("Revisar Docker") { store.section = .docker } }
                    if alert.identity != nil { Button("Revisar proceso") { store.reviewAlert(alert) } }
                    Button("Reconocer episodio") { Task { await store.suppressAlert(alert) } }
                    Button("Posponer 1 hora") { Task { await store.suppressAlert(alert, seconds: 3600) } }
                    Button("Posponer 24 horas") { Task { await store.suppressAlert(alert, seconds: 86400) } }
                } else { Text("Selecciona un aviso para revisar su evidencia.").foregroundStyle(.secondary) }
            }.padding(20)
        }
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
struct DockerView: View {
    @EnvironmentObject var store: ResourceStore
    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 14) {
                if let docker = store.snapshot?.docker {
                    Text("Estado: " + (docker.status ?? "no disponible") + " · " + (docker.context ?? "sin contexto")).font(.headline)
                    if let reason = docker.reason { Text(reason).foregroundStyle(.secondary) }
                    if let time = docker.measured_at { Text("Lectura: " + Date(timeIntervalSince1970: time).formatted()).font(.caption) }
                    if docker.truncated == true { Text("Inventario truncado; cobertura parcial.") }
                    Text("Dominio contenedor. No se suma a CPU ni RSS del host; revisar no autoriza borrar.").font(.caption).foregroundStyle(.secondary)
                    ForEach(docker.containers ?? []) { container in
                        GroupBox {
                            VStack(alignment: .leading, spacing: 6) {
                                Text(container.name ?? container.id).font(.headline)
                                Text(container.state ?? "Estado desconocido")
                                if let created = container.created_at { Text("Creado: " + created).font(.caption) }
                                if let started = container.started_at { Text("Inicio: " + started).font(.caption) }
                                if let finished = container.finished_at { Text("Fin: " + finished).font(.caption) }
                                if container.state == "exited" || container.state == "dead" || container.state == "created" {
                                    Text("Detenido: no consume CPU en ejecución; revisar retención").font(.caption).foregroundStyle(.secondary)
                                } else if container.state == "running", let cpu = container.cpu_percent, cpu < 1 {
                                    Text("CPU baja en esta muestra instantánea; no demuestra inactividad.").font(.caption).foregroundStyle(.secondary)
                                }
                                if let time = container.stats_measured_at { Text("Estadísticas: " + Date(timeIntervalSince1970: time).formatted()).font(.caption) }
                                Text("CPU contenedor " + (container.cpu_percent.map(Format.percent) ?? "—") + " · RAM " + (container.memory_bytes.map(Format.residentMemory) ?? "—"))
                                Text(container.compose_working_dir ?? "Origen desconocido").textSelection(.enabled)
                                Text("Origen: " + (container.ownership_status ?? "unknown") + " · " + (container.source ?? "sin evidencia")).font(.caption)
                                if let files = container.compose_config_files { Text("Config: " + files).font(.caption).textSelection(.enabled) }
                            }.frame(maxWidth: .infinity, alignment: .leading)
                        }
                    }
                    ForEach(docker.images ?? []) { image in Text("Imagen sin etiqueta: " + image.id + " · " + (image.reason ?? "Revisar; no implica que sea seguro eliminar")).font(.caption) }
                    if docker.status == "ready", docker.containers?.isEmpty != false { Text("Sin contenedores en este contexto.") }
                } else { Text("Docker no disponible en esta lectura.") }
            }.frame(maxWidth: .infinity, alignment: .leading)
        }
    }
}

struct OriginCoverageView: View {
    @EnvironmentObject var store: ResourceStore
    var body: some View {
        if let coverage = store.snapshot?.origin_coverage {
            VStack(alignment: .leading, spacing: 4) {
                Text("Origen: \(coverage.known_count ?? 0) conocidos · \(coverage.unknown_count ?? 0) desconocidos · \(coverage.queried_count ?? 0) consultados · \(coverage.cached_count ?? 0) en caché · límite \(coverage.max_identities ?? 256)")
                if let pending = coverage.queued_count ?? coverage.pending_count { Text("En espera: \(pending)") }
                if coverage.truncated == true { Text("Cobertura de origen truncada; las identidades restantes siguen visibles sin atribución.") }
            }.font(.caption).foregroundStyle(.secondary)
        }
    }
}
