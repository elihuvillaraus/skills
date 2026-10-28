import SwiftUI

private extension ContainerRecord {
    var sortCPU: Double { cpu_percent ?? -1 }
    var sortMemory: Int64 { memory_bytes ?? -1 }
    var sortUptime: Double { uptime_seconds ?? -1 }
    var sortDisk: Int64 { writable_bytes ?? -1 }
}
private enum DockerDisplay {
    static func tableBytes(_ value: Int64?) -> String { value.map { bytes($0) } ?? "—" }
    static func bytes(_ value: Int64?) -> String { value.map { ByteCountFormatter.string(fromByteCount: $0, countStyle: .file) } ?? "No disponible" }
    static func activity(_ value: DockerActivityClass) -> String {
        switch value {
        case .insufficient: return "La observación no basta para valorar actividad baja: se necesitan al menos 120 segundos continuos con CPU y entrada/salida disponibles."
        case .active: return "Se registró actividad durante la observación. Esta evidencia no determina la utilidad de la aplicación."
        case .quiet_candidate: return "La observación continua indica actividad baja de CPU y entrada/salida. Es un motivo para revisar, no una prueba de abandono."
        case .stopped_review: return "El contenedor está detenido. Revisa los datos que conserva antes de decidir si retirarlo."
        }
    }
    static func effect(_ value: DockerAction) -> String {
        switch value {
        case .start: return "Iniciar únicamente el contenedor revisado. La verificación confirma el estado del motor, no la salud de la aplicación."
        case .stop: return "Detener únicamente el contenedor revisado e interrumpir su servicio, conservando el contenedor y sus datos."
        case .restart: return "Reiniciar únicamente el contenedor revisado e interrumpir su servicio. También iniciará un contenedor detenido."
        case .project_down: return "Detener y eliminar únicamente los contenedores revisados del proyecto. Conservar los volúmenes, las imágenes, las cachés y las redes indicadas."
        }
    }
    static func action(_ value: DockerAction) -> String { [.stop:"Detener", .start:"Iniciar", .restart:"Reiniciar", .project_down:"Retirar proyecto"][value]! }
    static func step(_ value: DockerStepAction) -> String { [.start:"Iniciar", .stop:"Detener", .restart:"Reiniciar", .remove_container:"Eliminar contenedor", .remove_network:"Eliminar red"][value]! }
    static func outcome(_ value: DockerOutcome) -> String { [.pending:"Pendiente", .succeeded:"Verificado", .already_absent:"Ya ausente", .already_stopped:"Ya detenido", .blocked:"Bloqueado", .failed:"Falló", .unknown:"Resultado desconocido"][value]! }
    static func state(_ value: DockerOperationState) -> String { [.queued:"En espera", .running:"En curso", .completed:"Completada", .partial:"Parcial", .failed:"Falló", .unknown:"Resultado desconocido"][value]! }
}
struct DockerWorkspaceView: View {
    @EnvironmentObject var store: ResourceStore
    @ObservedObject var docker: DockerStore
    @State private var tab = "containers"
    @State private var filter = "all"
    @State private var sortOrder = [KeyPathComparator(\ContainerRecord.displayName)]
    private var inventory: DockerInventory? { store.snapshot?.docker }
    private var containers: [ContainerRecord] {
        (inventory?.containers ?? []).map { original in
            var row = original
            if let selected = docker.detail?.container, selected.id == row.id { row = selected.retainingCurrentStats(from:original,detailMeasuredAt:docker.detail?.measured_at,inventoryMeasuredAt:inventory?.measured_at) }
            if let measured = docker.disk?.containers.first(where: { $0.id == row.id }) {
                row.writable_bytes = row.writable_bytes ?? measured.writable_bytes
                row.rootfs_bytes = row.rootfs_bytes ?? measured.rootfs_bytes
            }
            return row
        }
    }
    private var rows: [ContainerRecord] {
        containers.filter { row in
            let searchMatch = docker.search.isEmpty || [row.name, row.id, row.compose_project, row.compose_service, row.compose_working_dir].compactMap { $0 }.joined(separator:" ").localizedCaseInsensitiveContains(docker.search)
            let review = row.canStart || row.state == "dead" || row.activity?.classification == .quiet_candidate || row.activity?.classification == .stopped_review
            return searchMatch && (filter == "all" || filter == "running" && row.state == "running" || filter == "stopped" && ["created","exited","dead"].contains(row.state ?? "") || filter == "review" && review)
        }.sorted(using: sortOrder)
    }
    var body: some View {
        VStack(alignment:.leading, spacing:12) {
            HStack {
                Picker("Vista de Docker", selection:$tab) {
                    Text("Contenedores").tag("containers")
                    Text("Disco").tag("disk")
                    Text("Revisión de uso").tag("review")
                }.pickerStyle(.segmented).frame(maxWidth:460)
                Spacer()
            }
            if let error = docker.error {
                VStack(alignment:.leading,spacing:6) {
                    Label(docker.recoveryPending ? "El resultado de la acción sigue siendo desconocido. Recupera el mismo resultado antes de iniciar otra acción." : "No se pudo completar la consulta o la revisión. Actualiza la lectura y vuelve a revisar la acción.",systemImage:"exclamationmark.triangle").foregroundStyle(.primary)
                    if docker.recoveryPending {
                        Button("Recuperar resultado") { Task { await docker.recoverExecution() } }.disabled(docker.executing)
                    } else {
                        Button("Volver a consultar",systemImage:"arrow.clockwise") {
                            Task {
                                if tab != "disk", let id = docker.selectedID { await docker.select(id) }
                                else { await docker.refreshDisk() }
                            }
                        }.disabled(docker.loadingDetail || docker.planning || docker.executing)
                    }
                    DisclosureGroup("Detalles del error") { Text(error).font(.caption).textSelection(.enabled) }
                }
            }
            if let operation = docker.operation { DockerOperationView(operation:operation, docker:docker) }
            if tab == "disk" { DockerDiskView(docker:docker) }
            else if tab == "review" { reviewView }
            else { containerTable }
            Divider()
            HStack {
                Text(inventory?.context ?? "Contexto no disponible")
                Spacer()
                Text("Inventario: " + UIFormat.date(inventory?.measured_at))
            }.font(.caption).foregroundStyle(.secondary)
            if let reason = inventory?.reason { Text(reason).font(.caption).foregroundStyle(.secondary) }
            if inventory?.truncated == true { Label("Inventario parcial; faltan identidades.", systemImage:"exclamationmark.triangle").font(.caption) }
        }
        .task { await docker.refreshDisk() }
        .sheet(item:$docker.plan) { plan in DockerPlanView(docker:docker, plan:plan) }
    }
    private var containerTable: some View {
        VStack(alignment:.leading, spacing:8) {
            HStack {
                Picker("Estado", selection:$filter) {
                    Text("Todos").tag("all"); Text("Activos").tag("running"); Text("Detenidos").tag("stopped"); Text("Para revisar").tag("review")
                }.frame(width:210)
                Spacer()
                Text("\(rows.count) de \(containers.count)").font(.caption).foregroundStyle(.secondary)
            }
            GeometryReader { geometry in
                ScrollView(.horizontal) {
                    Table(rows, selection:$docker.selectedID, sortOrder:$sortOrder) {
                TableColumn("Contenedor / proyecto", value:\.displayName) { row in
                    VStack(alignment:.leading, spacing:2) {
                        Text(row.displayName).lineLimit(1)
                        Text([row.compose_project,row.compose_service].compactMap{$0}.joined(separator:" · ")).font(.caption).foregroundStyle(.secondary).lineLimit(1)
                    }.help([row.displayName,row.compose_working_dir].compactMap{$0}.joined(separator:"\n"))
                }.width(min:120, ideal:180)
                TableColumn("Estado", value:\.stateLabel) { row in
                    Label { Text(row.stateLabel).foregroundStyle(.primary) } icon: {
                        Image(systemName:row.stateSymbol).foregroundStyle(row.state == "running" ? Color.green : Color.secondary)
                    }
                }.width(min:85, ideal:95)
                TableColumn("En ejecución", value:\.sortUptime) { row in
                    Text(row.state == "running" ? UIFormat.duration(row.uptime_seconds) : "—").monospacedDigit()
                }.width(min:80, ideal:90)
                TableColumn("CPU", value:\.sortCPU) { row in
                    Text(row.cpu_percent.map(Format.percent) ?? "—").monospacedDigit().frame(maxWidth:.infinity,alignment:.trailing)
                }.width(min:50, ideal:60)
                TableColumn("RAM", value:\.sortMemory) { row in
                    Text(row.memory_bytes.map(Format.residentMemory) ?? "—").help(row.memory_bytes == nil ? "RAM no disponible" : "RAM del contenedor").monospacedDigit().frame(maxWidth:.infinity,alignment:.trailing)
                }.width(min:55, ideal:65)
                TableColumn("Escritura", value:\.sortDisk) { row in
                    Text(DockerDisplay.tableBytes(row.writable_bytes ?? docker.disk?.containers.first{$0.id == row.id}?.writable_bytes)).help("Capa de escritura; una lectura ausente no equivale a cero.").monospacedDigit().frame(maxWidth:.infinity,alignment:.trailing)
                }.width(min:70, ideal:80)
            }.tableStyle(.inset(alternatesRowBackgrounds:true))
            .overlay {
                if rows.isEmpty {
                    ContentUnavailableView(docker.search.isEmpty && filter == "all" ? "Sin contenedores disponibles" : "Sin coincidencias", systemImage:"shippingbox", description:Text(docker.search.isEmpty && filter == "all" ? "El inventario del contexto local aparecerá aquí. Revisa la conexión de Docker si esperabas contenedores." : "Cambia la búsqueda o el filtro de estado."))
                }
            }
            .onChange(of:docker.selectedID) { _, id in
                guard let id else { return }
                store.showInspector = true
                Task { await docker.select(id) }
            }
            .frame(width:max(geometry.size.width,610),height:geometry.size.height)
                }
            }
            Text("CPU y RAM: dominio del contenedor; no se suman al equipo. Selecciona una fila para inspeccionar y revisar acciones.").font(.caption).foregroundStyle(.secondary)
        }
    }
    private var reviewView: some View {
        VStack(alignment:.leading, spacing:10) {
            Text("Revisar con evidencia").font(.headline)
            Text("La antigüedad y una muestra de CPU baja no demuestran abandono. La continuidad solo cuenta mientras se observa; solicitudes y utilidad de la aplicación pueden no estar disponibles.").foregroundStyle(.secondary)
            List {
                ForEach(containers.filter { docker.search.isEmpty || [$0.name,$0.compose_project,$0.compose_working_dir].compactMap{$0}.joined(separator:" ").localizedCaseInsensitiveContains(docker.search) }) { row in
                    Button {
                        store.showInspector = true
                        Task { await docker.select(row.id) }
                    } label: {
                        HStack {
                            VStack(alignment:.leading,spacing:4) {
                                Text(row.displayName).foregroundStyle(.primary)
                                Text(row.reviewLabel).font(.caption).foregroundStyle(.secondary)
                                if let activity = row.activity {
                                    Text("\(activity.sample_count ?? 0) muestras · " + UIFormat.duration(activity.observed_seconds) + " observados").font(.caption).foregroundStyle(.secondary)
                                }
                            }
                            Spacer()
                            Text(row.stateLabel).foregroundStyle(.secondary)
                            Image(systemName:"chevron.right").foregroundStyle(.secondary)
                        }.contentShape(Rectangle())
                    }.buttonStyle(.plain)
                }
                if containers.isEmpty { Text("Sin identidades para revisar en este inventario.").foregroundStyle(.secondary) }
                ForEach(inventory?.images ?? []) { image in
                    VStack(alignment:.leading) {
                        Text("Imagen sin etiqueta: " + image.id).textSelection(.enabled)
                        Text((image.reason ?? "Revisar retención") + " · " + DockerDisplay.bytes(image.size_bytes)).font(.caption).foregroundStyle(.secondary)
                    }
                }
            }
        }
    }
}

extension DockerDiskVolume: Identifiable {
    var id: String { name }
}
private struct DockerDiskView: View {
    @EnvironmentObject var store: ResourceStore
    @ObservedObject var docker: DockerStore
    private func name(_ id: String) -> String {
        store.snapshot?.docker?.containers?.first { $0.id == id }?.displayName ?? String(id.prefix(12))
    }
    private func tableHeight(_ count: Int) -> CGFloat { CGFloat(min(240,max(85,count * 30 + 32))) }
    var body: some View {
        VStack(alignment:.leading, spacing:12) {
            HStack {
                Text("Disco de Docker").font(.headline); Spacer()
                if docker.measuring || docker.disk?.active == true { ProgressView().controlSize(.small) }
                Button("Medir disco",systemImage:"internaldrive") { Task { await docker.measureDisk() } }.disabled(docker.measuring || docker.disk?.active == true)
            }
            Text("La capa de escritura pertenece al contenedor; raíces e imágenes pueden compartir datos. No sumes las columnas ni interpretes el total como espacio recuperable.").font(.callout).foregroundStyle(.secondary)
            if let disk = docker.disk, disk.status != "idle" {
                Text((disk.active ? "Medición en curso" : disk.status == "completed" ? "Medición terminada" : disk.status == "partial" ? "Medición parcial" : "Medición no disponible") + " · " + UIFormat.date(disk.measured_at)).font(.caption)
                ScrollView {
                    VStack(alignment:.leading,spacing:14) {
                        HStack {
                            LabeledContent("Archivo Docker · asignado", value:DockerDisplay.bytes(disk.docker_backing_bytes))
                            Spacer()
                        }
                        Text("El archivo de Docker Desktop no se atribuye por completo a estos contenedores ni garantiza liberación.").font(.caption).foregroundStyle(.secondary)
                        Text("Contenedores · \(disk.containers.count)").font(.headline)
                        Table(disk.containers.sorted { ($0.writable_bytes ?? -1) > ($1.writable_bytes ?? -1) }, selection:$docker.selectedID) {
                            TableColumn("Contenedor") { row in Text(name(row.id)).lineLimit(1).help(row.id) }.width(min:120,ideal:200)
                            TableColumn("Escritura") { row in Text(DockerDisplay.tableBytes(row.writable_bytes)).help("Una lectura ausente se muestra como —; no equivale a cero.").monospacedDigit() }.width(min:100,ideal:120)
                            TableColumn("Raíz compartible") { row in Text(DockerDisplay.tableBytes(row.rootfs_bytes)).help("Una lectura ausente se muestra como —; no equivale a cero.").monospacedDigit() }.width(min:115,ideal:130)
                        }.tableStyle(.inset(alternatesRowBackgrounds:true)).frame(height:tableHeight(disk.containers.count))
                        .onChange(of:docker.selectedID) { _, id in
                            guard let id else { return }; store.showInspector = true
                            Task { await docker.select(id) }
                        }
                        Text("Volúmenes retenidos · \(disk.volumes.count)").font(.headline)
                        Table(disk.volumes.sorted { ($0.size_bytes ?? -1) > ($1.size_bytes ?? -1) }) {
                            TableColumn("Volumen") { row in Text(row.name).lineLimit(1).help(row.name) }.width(min:120,ideal:220)
                            TableColumn("Tamaño") { row in Text(DockerDisplay.tableBytes(row.size_bytes)).help("Una lectura ausente se muestra como —; no equivale a cero.").monospacedDigit() }.width(min:100,ideal:120)
                            TableColumn("Referencias") { row in Text(row.links.map(String.init) ?? "—").monospacedDigit() }.width(min:80,ideal:90)
                        }.tableStyle(.inset(alternatesRowBackgrounds:true)).frame(height:tableHeight(disk.volumes.count))
                        Text("Imágenes · \(disk.images.count)").font(.headline)
                        Table(disk.images.sorted { ($0.unique_bytes ?? -1) > ($1.unique_bytes ?? -1) }) {
                            TableColumn("Imagen") { row in Text(String(row.id.prefix(16))).lineLimit(1).help(row.id) }.width(min:100,ideal:150)
                            TableColumn("Total") { row in Text(DockerDisplay.tableBytes(row.size_bytes)).help("Una lectura ausente se muestra como —; no equivale a cero.").monospacedDigit() }.width(min:85,ideal:100)
                            TableColumn("Compartido") { row in Text(DockerDisplay.tableBytes(row.shared_bytes)).help("Una lectura ausente se muestra como —; no equivale a cero.").monospacedDigit() }.width(min:95,ideal:110)
                            TableColumn("Exclusivo") { row in Text(DockerDisplay.tableBytes(row.unique_bytes)).help("Una lectura ausente se muestra como —; no equivale a cero.").monospacedDigit() }.width(min:85,ideal:100)
                        }.tableStyle(.inset(alternatesRowBackgrounds:true)).frame(height:tableHeight(disk.images.count))
                        DockerCoverageView(coverage:disk.coverage)
                        DisclosureGroup("Identidades y método de medición") {
                            VStack(alignment:.leading,spacing:8) {
                                LabeledContent("Archivo Docker · tamaño lógico",value:DockerDisplay.bytes(disk.docker_backing_logical_bytes))
                                ForEach(disk.containers) { row in
                                    Text(name(row.id) + " · " + row.id + " · " + (row.disk_status ?? "Sin estado") + " · " + (row.disk_reason ?? "Sin observaciones")).font(.caption).textSelection(.enabled)
                                }
                                ForEach(disk.images) { row in Text(row.id + " · " + (row.status ?? "Sin estado")).font(.caption).textSelection(.enabled) }
                                ForEach(Array(disk.volumes.enumerated()),id:\.offset) { _, row in Text(row.name + " · " + (row.status ?? "Sin estado")).font(.caption).textSelection(.enabled) }
                            }.padding(.top,6)
                        }
                    }.frame(maxWidth:.infinity,alignment:.leading).padding(.vertical,6)
                }
            } else { ContentUnavailableView("Disco sin medir",systemImage:"internaldrive",description:Text("Pulsa Medir disco para comparar contenedores, volúmenes e imágenes. CPU y RAM siguen disponibles de forma independiente.")) }
        }
    }
}

struct DockerInspectorView: View {
    @EnvironmentObject var store: ResourceStore
    @ObservedObject var docker: DockerStore
    private var selected: ContainerRecord? {
        let inventory = store.snapshot?.docker?.containers?.first { $0.id == docker.selectedID }
        if let detail = docker.detail?.container, detail.id == docker.selectedID {
            return detail.retainingCurrentStats(from:inventory,detailMeasuredAt:docker.detail?.measured_at,inventoryMeasuredAt:store.snapshot?.docker?.measured_at)
        }
        return inventory
    }
    var body: some View {
        ScrollView {
            VStack(alignment:.leading,spacing:14) {
                if let row = selected {
                    Label(row.displayName,systemImage:"shippingbox").font(.title3).textSelection(.enabled)
                    Label { Text(row.stateLabel).foregroundStyle(.primary) } icon: {
                        Image(systemName:row.stateSymbol).foregroundStyle(row.state == "running" ? Color.green : Color.secondary)
                    }
                    if docker.loadingDetail { ProgressView("Consultando identidad…").controlSize(.small) }
                    HStack {
                        Text("Detalle: " + UIFormat.date(docker.detail?.measured_at)).font(.caption).foregroundStyle(.secondary)
                        Spacer()
                        Button("Actualizar detalle",systemImage:"arrow.clockwise") { Task { await docker.select(row.id) } }.labelStyle(.iconOnly).disabled(docker.loadingDetail)
                    }
                    metrics(row)
                    Divider()
                    actions(row)
                    Divider()
                    activity(row)
                    DisclosureGroup("Identidad y origen") {
                        VStack(alignment:.leading,spacing:8) {
                            Text(row.id).font(.caption.monospaced()).textSelection(.enabled)
                            LabeledContent("Creado",value:UIFormat.date(row.created_at))
                            LabeledContent("Inicio",value:UIFormat.date(row.started_at))
                            LabeledContent("Fin",value:UIFormat.date(row.finished_at))
                            Text("Proyecto: " + (row.compose_project ?? "No disponible"))
                            Text("Servicio: " + (row.compose_service ?? "No disponible"))
                            Text(row.compose_working_dir ?? "Origen desconocido").textSelection(.enabled)
                            if let files = row.compose_config_files { Text(files).font(.caption).textSelection(.enabled) }
                            Text("Origen: " + (row.ownership_status ?? "desconocido") + " · " + (row.source ?? "sin evidencia")).font(.caption)
                            if let domain = row.accounting_domain { Text("Dominio: " + domain).font(.caption) }
                            if let detail = docker.detail { DockerCoverageView(coverage:detail.coverage) }
                        }.padding(.top,8)
                    }
                    if let mounts = row.mounts {
                        DisclosureGroup("Montajes · \(mounts.count)") {
                            ForEach(Array(mounts.enumerated()),id:\.offset) { _, mount in
                                VStack(alignment:.leading) {
                                    Text(mount.name ?? mount.type ?? "Montaje")
                                    Text(mount.destination ?? "Destino desconocido").font(.caption).textSelection(.enabled)
                                    Text(mount.read_write == true ? "Lectura y escritura" : mount.read_write == false ? "Solo lectura" : "Permisos desconocidos").font(.caption).foregroundStyle(.secondary)
                                }.frame(maxWidth:.infinity,alignment:.leading).padding(.vertical,3)
                            }
                        }
                    }
                    if let networks = row.networks {
                        DisclosureGroup("Redes · \(networks.count)") {
                            ForEach(Array(networks.enumerated()),id:\.offset) { _, network in Text(network.name ?? network.id ?? "Red desconocida").textSelection(.enabled) }
                        }
                    }
                } else { ContentUnavailableView("Selecciona un contenedor",systemImage:"shippingbox",description:Text("Revisa su identidad, mediciones y acciones antes de efectuar cambios.")) }
            }.padding(20)
        }
    }
    private func metrics(_ row: ContainerRecord) -> some View {
        VStack(alignment:.leading,spacing:8) {
            if row.state == "running" { LabeledContent("En ejecución",value:UIFormat.duration(row.uptime_seconds)) }
            else { LabeledContent("Detenido desde",value:UIFormat.date(row.finished_at)) }
            LabeledContent("CPU del contenedor",value:row.cpu_percent.map(Format.percent) ?? "No disponible").help("100% corresponde a un CPU lógico del entorno Docker; puede superar 100%. Este dominio es independiente del Mac.")
            LabeledContent("RAM del contenedor",value:row.memory_bytes.map(Format.residentMemory) ?? "No disponible")
            Text("Estadísticas: " + UIFormat.date(row.stats_measured_at) + ". Dominio contenedor, independiente del equipo.").font(.caption).foregroundStyle(.secondary)
            let disk = docker.disk?.containers.first{$0.id == row.id}
            LabeledContent("Capa de escritura",value:DockerDisplay.bytes(row.writable_bytes ?? disk?.writable_bytes))
            LabeledContent("Raíz compartible",value:DockerDisplay.bytes(row.rootfs_bytes ?? disk?.rootfs_bytes))
            if let reason = row.disk_reason ?? disk?.disk_reason { Text(reason).font(.caption).foregroundStyle(.secondary) }
            Text("Los volúmenes se contabilizan aparte. Una cifra desconocida no implica que no haya datos.").font(.caption).foregroundStyle(.secondary)
        }.monospacedDigit()
    }
    private func actions(_ row: ContainerRecord) -> some View {
        VStack(alignment:.leading,spacing:8) {
            Text("Acciones revisadas").font(.headline)
            HStack {
                if row.canStart { Button("Iniciar…") { Task { await docker.review(.start,container:row) } } }
                if row.canStop { Button("Detener…") { Task { await docker.review(.stop,container:row) } } }
                if row.canRestart { Button("Reiniciar…") { Task { await docker.review(.restart,container:row) } } }
            }
            if row.compose_project?.isEmpty == false {
                Button("Retirar proyecto…",role:.destructive) { Task { await docker.review(.project_down,container:row) } }
            }
            if !row.canRestart { Text("El estado actual no permite iniciar, detener o reiniciar con seguridad.").font(.caption).foregroundStyle(.secondary) }
            if docker.planning { ProgressView("Preparando revisión…").controlSize(.small) }
            Text("Primero se revisan los destinos y efectos exactos. Retirar conserva volúmenes, imágenes y cachés.").font(.caption).foregroundStyle(.secondary)
        }.disabled(docker.planning || docker.executing || docker.operation?.active == true || docker.recoveryPending)
    }
    private func activity(_ row: ContainerRecord) -> some View {
        VStack(alignment:.leading,spacing:8) {
            Text(row.reviewLabel).font(.headline)
            if let activity = row.activity {
                Text("\(activity.sample_count ?? 0) muestras · " + UIFormat.duration(activity.observed_seconds) + " observados").monospacedDigit()
                Text("Lectura: " + UIFormat.date(activity.measured_at)).font(.caption)
                Text(DockerDisplay.activity(activity.classification)).font(.callout).foregroundStyle(.secondary)
                Text("Una lectura ausente de red o disco no equivale a cero. Las solicitudes y la utilidad de la aplicación pueden no estar disponibles.").font(.caption).foregroundStyle(.secondary)
                DisclosureGroup("Razones y cobertura originales") {
                    VStack(alignment:.leading,spacing:6) {
                        ForEach(activity.reasons ?? [],id:\.self) { Text($0).textSelection(.enabled) }
                        if let coverage = activity.coverage {
                            switch coverage {
                            case .detail(let value): DockerCoverageView(coverage:value)
                            case .label(let label): Text("Cobertura original: " + label).textSelection(.enabled)
                            }
                        }
                    }.font(.caption).padding(.top,6)
                }
                DisclosureGroup("Muestras observadas") {
                    ForEach(Array((activity.samples ?? []).enumerated()),id:\.offset) { _, sample in
                        VStack(alignment:.leading,spacing:3) {
                            Text(UIFormat.date(sample.measured_at)).font(.caption)
                            Text("CPU: " + (sample.cpu_percent.map(Format.percent) ?? "No disponible") + " · RAM: " + DockerDisplay.bytes(sample.memory_bytes)).font(.caption)
                            Text("Red recibida/enviada: " + DockerDisplay.bytes(sample.network_rx_bytes) + " / " + DockerDisplay.bytes(sample.network_tx_bytes)).font(.caption)
                            Text("Disco leído/escrito: " + DockerDisplay.bytes(sample.block_read_bytes) + " / " + DockerDisplay.bytes(sample.block_write_bytes)).font(.caption)
                        }.padding(.vertical,4)
                    }
                }
            } else { Text("Todavía no hay evidencia de observación continua para esta identidad.").font(.caption).foregroundStyle(.secondary) }
            Text("CPU baja y antigüedad no prueban abandono. Las solicitudes y la utilidad de la aplicación pueden no estar disponibles; no se selecciona ninguna acción automáticamente.").font(.caption).foregroundStyle(.secondary)
        }
    }
}

private struct DockerCoverageView: View {
    let coverage: DockerCoverage
    var body: some View {
        VStack(alignment:.leading,spacing:4) {
            Label(coverage.complete ? "Cobertura completa" : "Cobertura parcial",systemImage:coverage.complete ? "checkmark.circle" : "exclamationmark.triangle")
            if !coverage.reasons.isEmpty {
                DisclosureGroup("Detalles de cobertura") {
                    ForEach(coverage.reasons,id:\.self) { Text($0).textSelection(.enabled) }
                }
            }
        }.font(.caption).foregroundStyle(.secondary)
    }
}
private struct DockerTargetView: View {
    let target: DockerTarget
    var body: some View {
        VStack(alignment:.leading,spacing:6) {
            Text(target.name ?? target.id).font(.headline)
            Text(target.kind + " · " + target.id).font(.caption.monospaced()).textSelection(.enabled)
            if let state = target.state { Text("Estado revisado: " + state).font(.caption) }
            if target.kind == "container" {
                Text("Capa de escritura: " + DockerDisplay.bytes(target.writable_bytes)).font(.caption)
            }
            ForEach(Array(target.steps.enumerated()),id:\.offset) { _, step in
                HStack(alignment:.top) {
                    Text(DockerDisplay.step(step.action)); Spacer()
                    Text(DockerDisplay.outcome(step.outcome)).foregroundStyle(step.outcome == .failed || step.outcome == .unknown || step.outcome == .blocked ? Color.orange : Color.secondary)
                }.font(.callout)
                if let code = step.error_code { Text(code).font(.caption).textSelection(.enabled) }
                if let at = step.verified_at { Text("Verificado: " + UIFormat.date(at)).font(.caption).foregroundStyle(.secondary) }
            }
        }.padding(.vertical,6)
    }
}
struct DockerOperationView: View {
    let operation: DockerOperation
    @ObservedObject var docker: DockerStore
    @State private var expanded = false
    var body: some View {
        DisclosureGroup(isExpanded:$expanded) {
            ScrollView {
                VStack(alignment:.leading,spacing:8) {
                    Text(operation.operation_id).font(.caption.monospaced()).textSelection(.enabled)
                    ForEach(operation.targets) { DockerTargetView(target:$0) }
                    ForEach(operation.warnings,id:\.self) { Text($0).font(.caption).foregroundStyle(.secondary) }
                    if operation.reinspection_required { Text("Vuelve a inspeccionar las identidades. El resultado parcial o desconocido no se reintenta automáticamente.").font(.caption).foregroundStyle(.orange) }
                    Button("Consultar resultado") { Task { await docker.pollOperation() } }
                }.frame(maxWidth:.infinity,alignment:.leading)
            }.frame(maxHeight:220)
        } label: {
            HStack {
                if operation.active { ProgressView().controlSize(.small) }
                Label(DockerDisplay.action(operation.operation) + " · " + DockerDisplay.state(operation.state),systemImage:operation.state == .completed ? "checkmark.circle" : "clock")
            }
        }
    }
}
private struct DockerPlanView: View {
    @ObservedObject var docker: DockerStore
    let plan: DockerPlan
    @Environment(\.dismiss) private var dismiss
    @State private var confirmation = ""
    @State private var acknowledged = false
    var body: some View {
        VStack(alignment:.leading,spacing:14) {
            Text("Revisar: " + DockerDisplay.action(plan.operation)).font(.title2)
            ScrollView {
                VStack(alignment:.leading,spacing:14) {
                    Text(DockerDisplay.effect(plan.operation)).textSelection(.enabled)
                    if plan.operation != .start {
                        Label("Detener o reiniciar interrumpe el servicio. Docker concede 10 segundos y después puede enviar SIGKILL para forzar la terminación.",systemImage:"exclamationmark.triangle").foregroundStyle(.orange)
                    }
                    if plan.operation == .restart { Text("Reiniciar también inicia un contenedor que esté detenido. La verificación confirma el estado del motor, no la salud de la aplicación.") }
                    if plan.operation == .project_down {
                        Text("Se eliminarán los contenedores revisados y sus capas de escritura. Su contenido se pierde aunque su tamaño sea desconocido. Los volúmenes, imágenes y cachés se conservan; un volumen anónimo puede necesitar reconexión manual.").foregroundStyle(.orange)
                    }
                    ForEach(plan.targets) { DockerTargetView(target:$0) }
                    retained("Volúmenes que se conservan",plan.retained_volumes)
                    retained("Imágenes que se conservan",plan.retained_images)
                    retained("Redes que se conservan",plan.retained_networks)
                    DockerCoverageView(coverage:plan.coverage)
                    DisclosureGroup("Detalles originales del motor") {
                        VStack(alignment:.leading,spacing:8) {
                            Text(plan.effect).textSelection(.enabled)
                            ForEach(plan.warnings,id:\.self) { Text($0).textSelection(.enabled) }
                        }.font(.caption).padding(.top,6)
                    }
                    if plan.requires_irreversible_acknowledgement || plan.operation == .project_down {
                        Toggle("Entiendo la pérdida irreversible de las capas de escritura revisadas.",isOn:$acknowledged)
                    }
                    Text("Escribe exactamente: " + plan.confirmation).textSelection(.enabled)
                    TextField("Confirmación",text:$confirmation).textFieldStyle(.roundedBorder)
                }.frame(maxWidth:.infinity,alignment:.leading).padding(.trailing,8)
            }
            Divider()
            TimelineView(.periodic(from:.now,by:1)) { context in
                let expired = plan.isExpired(at:context.date.timeIntervalSince1970)
                HStack {
                    Text(expired ? "Plan caducado. Cierra y prepara otra revisión." : "Caduca en \(max(0,Int(plan.expires_at - context.date.timeIntervalSince1970))) s").font(.caption).foregroundStyle(expired ? Color.orange : Color.secondary)
                    Spacer()
                    Button("Cerrar") { dismiss() }.disabled(docker.executing)
                    Button("Confirmar " + DockerDisplay.action(plan.operation)) {
                        Task {
                            await docker.execute(confirmation:confirmation,irreversibleAcknowledged:acknowledged)
                            if docker.plan == nil { dismiss() }
                        }
                    }.disabled(expired || docker.executing || !plan.coverage.complete || plan.targets.isEmpty || confirmation != plan.confirmation || ((plan.requires_irreversible_acknowledgement || plan.operation == .project_down) && !acknowledged))
                }
            }
        }.padding(24).frame(width:620,height:650).interactiveDismissDisabled(docker.executing)
    }
    private func retained(_ title: String,_ rows: [DockerRetained]) -> some View {
        VStack(alignment:.leading,spacing:5) {
            Text(title).font(.headline)
            if rows.isEmpty { Text("Ninguno identificado en este plan.").font(.caption).foregroundStyle(.secondary) }
            ForEach(Array(rows.enumerated()),id:\.offset) { _, row in
                Text((row.name ?? row.id ?? "Identidad no disponible") + " · " + (["preserved":"Conservado", "external_or_unverified":"Externo, compartido o sin propiedad verificada"][row.reason ?? ""] ?? row.reason ?? "Conservado")).font(.callout).textSelection(.enabled)
            }
        }
    }
}
