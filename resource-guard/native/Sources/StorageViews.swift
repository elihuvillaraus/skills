import SwiftUI
import Charts

func storageBytes(_ value: Int64?) -> String { value.map { ByteCountFormatter.string(fromByteCount: $0, countStyle: .binary) } ?? "No disponible" }
struct StorageView: View {
    @ObservedObject var storage: StorageStore
    var onInspect: () -> Void = {}
    @State private var irreversibleConfirmed = false
    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            if let error = storage.error { Text(error).foregroundStyle(.red).textSelection(.enabled) }
            ForEach(storage.volumes?.warnings ?? [], id: \.self) { warning in
                Label(warning, systemImage: "exclamationmark.triangle").font(.callout).foregroundStyle(.orange).textSelection(.enabled)
            }
            ForEach(storage.volumes?.volumes ?? []) { volume in
                VStack(alignment: .leading, spacing: 6) {
                    HStack(alignment: .firstTextBaseline) {
                        Label(UIFormat.pathTitle(volume.mount_path), systemImage: "internaldrive").font(.headline).help(volume.mount_path)
                        Spacer()
                        Text(storageBytes(volume.available_bytes) + " disponibles").monospacedDigit()
                        Text("de " + storageBytes(volume.total_bytes)).foregroundStyle(.secondary).monospacedDigit()
                    }.font(.callout)
                    if let reason = volume.reason { Text(reason).font(.callout).foregroundStyle(.secondary) }
                    DisclosureGroup("Historial de capacidad · " + UIFormat.date(volume.measured_at)) {
                        StorageHistory(samples: storage.volumes?.samples.filter { $0.volume_id == volume.id } ?? []).padding(.top, 8)
                    }.font(.callout).foregroundStyle(.secondary)
                }
            }
            Picker("Categoría", selection: $storage.category) {
                Text("Carpetas").tag("folders"); Text("Desarrollo").tag("development")
                Text("Worktrees").tag("worktrees"); Text("Docker").tag("docker")
            }.pickerStyle(.segmented)
            HStack {
                Menu(storage.rootIDs.isEmpty ? "Ámbitos predeterminados" : "Ámbitos (\(storage.rootIDs.count))") {
                    ForEach(storage.volumes?.roots ?? []) { root in
                        Toggle(root.title ?? root.path ?? root.id, isOn: Binding(get: { storage.rootIDs.contains(root.id) }, set: { if $0 { storage.rootIDs.insert(root.id) } else { storage.rootIDs.remove(root.id) } }))
                    }
                }
                Button("Analizar") { Task { await storage.startScan() } }.buttonStyle(.borderedProminent).disabled(storage.loading || storage.scan?.active == true)
                if storage.scan?.active == true { Button("Cancelar análisis") { Task { await storage.cancelScan() } } }
                Spacer()
                Toggle("Recibos de Papelera", isOn: $storage.showReceipts).toggleStyle(.checkbox)
            }
            if let scan = storage.scan {
                Text("\(storageStatusLabel(scan.state)) · \(scan.coverage.processed_entries) entradas · \(storage.objects.count) cargados de \(scan.total_objects) · \(storageStatusLabel(scan.coverage.status))").font(.callout)
                if scan.active { ProgressView().progressViewStyle(.linear) }
                if let root = scan.current_root { Text(root).font(.callout).textSelection(.enabled) }
                if !scan.coverage.reasons.isEmpty || !scan.coverage.pending_roots.isEmpty {
                    DisclosureGroup("Cobertura: \(scan.coverage.reasons.count) avisos · \(scan.coverage.pending_roots.count) rutas pendientes") {
                        ScrollView {
                            Text((scan.coverage.reasons + scan.coverage.pending_roots).joined(separator: "\n"))
                                .font(.callout).foregroundStyle(.secondary).textSelection(.enabled)
                                .frame(maxWidth: .infinity, alignment: .leading)
                        }.frame(maxHeight: 90)
                    }.font(.callout)
                }
            }
            HStack {
                Text(storage.showReceipts ? "\(storage.receipts.count) recibos" : "\(storage.rows.count) visibles de \(storage.objects.count) cargados").foregroundStyle(.secondary)
                Spacer()
                if !storage.showReceipts { Toggle("Mayor tamaño primero", isOn: $storage.largestFirst).toggleStyle(.checkbox) }
            }.font(.callout)
            if storage.showReceipts {
                List(storage.receipts.filter { storage.search.isEmpty || ($0.original_path + " " + $0.actual_trash_path).localizedStandardContains(storage.search) }) { receipt in
                    HStack(spacing: 10) {
                        selection(receipt.id)
                        VStack(alignment: .leading, spacing: 4) {
                            Text(UIFormat.compactPath(receipt.original_path)).lineLimit(1).truncationMode(.middle).help(receipt.original_path)
                            Text(UIFormat.compactPath(receipt.actual_trash_path)).font(.callout).foregroundStyle(.secondary).lineLimit(1).truncationMode(.middle).help(receipt.actual_trash_path)
                            Text(storageStatusLabel(receipt.status) + " · " + UIFormat.date(receipt.action_time)).font(.callout).foregroundStyle(.secondary)
                        }.textSelection(.enabled)
                        Spacer()
                        Text(storageBytes(receipt.allocated_bytes)).monospacedDigit()
                    }.padding(.vertical, 4)
                    .contextMenu {
                        Button("Copiar ruta original") { NSPasteboard.general.clearContents(); NSPasteboard.general.setString(receipt.original_path, forType: .string) }
                        Button("Mostrar en Papelera") { NSWorkspace.shared.activateFileViewerSelecting([URL(fileURLWithPath: receipt.actual_trash_path)]) }
                    }
                }
                .listStyle(.inset(alternatesRowBackgrounds: true))
                .overlay {
                    if storage.receipts.isEmpty { ContentUnavailableView("Sin recibos de Papelera", systemImage: "trash", description: Text("Los traslados realizados desde Recursos aparecerán aquí para revisar su eliminación permanente.")) }
                    else if !storage.search.isEmpty && !storage.receipts.contains(where: { ($0.original_path + " " + $0.actual_trash_path).localizedStandardContains(storage.search) }) { ContentUnavailableView.search(text: storage.search) }
                }
            } else {
                Table(storage.rows, selection: $storage.inspectedID) {
                    TableColumn("Elegir") { row in selection(row.id).accessibilityLabel("Seleccionar \(row.title) para revisión") }.width(42)
                    TableColumn("Carpeta / objeto") { row in
                        HStack(spacing: 9) {
                            Image(systemName: (row.kind == "file" || row.entry_type == "regular_file") ? "doc" : row.kind == "folder" ? "folder" : row.kind == "worktree" ? "arrow.triangle.branch" : row.kind.hasPrefix("docker_") ? "shippingbox" : "hammer").foregroundStyle(.secondary).frame(width: 20)
                            VStack(alignment: .leading, spacing: 3) {
                                Text(row.title).fontWeight(.medium).lineLimit(1)
                                Text(row.path.map { UIFormat.compactPath($0) } ?? "Sin ruta local").font(.callout).foregroundStyle(.secondary).lineLimit(1).truncationMode(.middle)
                            }.padding(.vertical, 4)
                        }.help(row.path ?? row.title)
                    }.width(min: 130, ideal: 250)
                    TableColumn("Asignado") { row in Text(storageBytes(row.allocated_bytes)).monospacedDigit().frame(maxWidth: .infinity, alignment: .trailing) }.width(min: 80, ideal: 90, max: 115)
                    TableColumn("Cobertura") { row in
                        Label(storageStatusLabel(row.coverage.status), systemImage: row.coverage.status == "complete" ? "checkmark.circle" : "info.circle").foregroundStyle(.secondary).lineLimit(1)
                    }.width(min: 85, ideal: 105, max: 125)
                }
                .tableStyle(.inset(alternatesRowBackgrounds: true))
                .clipShape(RoundedRectangle(cornerRadius: 8))
                .overlay { RoundedRectangle(cornerRadius: 8).stroke(.separator, lineWidth: 0.5) }
                .overlay {
                    if storage.rows.isEmpty {
                        if storage.scan?.active == true {
                            ContentUnavailableView("Análisis en curso", systemImage: "externaldrive.badge.magnifyingglass", description: Text("Los objetos aparecerán a medida que se midan los ámbitos seleccionados."))
                        } else if storage.scan == nil {
                            ContentUnavailableView("Analiza el almacenamiento", systemImage: "internaldrive", description: Text("Elige una categoría y pulsa Analizar. Los ámbitos predeterminados están disponibles en el menú Ámbitos."))
                        } else if !storage.search.isEmpty {
                            ContentUnavailableView.search(text: storage.search)
                        } else {
                            ContentUnavailableView("Sin objetos en esta categoría", systemImage: "folder", description: Text("Revisa la cobertura del análisis o elige otra categoría y vuelve a analizar."))
                        }
                    }
                }
                .accessibilityLabel("Objetos de almacenamiento. Selecciona una fila para inspeccionar; usa las casillas para revisión por lotes.")
            }
            HStack(spacing: 12) {
                Text(storage.selectedIDs.isEmpty ? "Marca las casillas de los objetos que quieras revisar." : "\(storage.selectedIDs.count) seleccionados para revisión").font(.callout).foregroundStyle(.secondary)
                Spacer()
                Menu("Revisar selección…") {
                    if storage.showReceipts {
                        Button("Revisar eliminación permanente…", role: .destructive) { Task { await storage.review("purge_receipts") } }.disabled(storage.selectedIDs.isEmpty)
                    } else {
                        Button("Revisar traslado a Papelera…") { Task { await storage.review("trash_generated") } }.disabled(!canReview("trash_generated"))
                        Button("Eliminar generados definitivamente…", role: .destructive) { Task { await storage.review("purge_generated") } }.disabled(!canReview("purge_generated"))
                        Button("Revisar retirada de worktree…") { Task { await storage.review("remove_worktree") } }.disabled(!canReview("remove_worktree"))
                    }
                }.disabled(storage.selectedIDs.isEmpty || (!storage.showReceipts && !canReview("trash_generated") && !canReview("purge_generated") && !canReview("remove_worktree")))
            }
            if let operation = storage.operation {
                Text("Operación \(operation.operation_id): \(storageStatusLabel(operation.state))").font(.headline)
                DisclosureGroup("Resultados (\(operation.results.count))") {
                    ScrollView {
                        VStack(alignment: .leading, spacing: 8) {
                ForEach(operation.results) { result in
                    VStack(alignment: .leading) {
                        Text("\(result.path): \(operation.active && result.status == "failed" && result.reason == nil ? "En curso" : storageStatusLabel(result.status))" + (result.reason.map { " · " + $0 } ?? "")).font(.callout).textSelection(.enabled)
                        if let path = result.recovery_path {
                            Text("Ruta de recuperación: \(path)").font(.callout).textSelection(.enabled)
                            Button("Mostrar recuperación en Finder") { NSWorkspace.shared.activateFileViewerSelecting([URL(fileURLWithPath: path)]) }
                        }
                    }
                }
                        }
                    }.frame(maxHeight: 120)
                }
                ForEach(operation.volumes_after) { after in
                    if let before = operation.volumes_before.first(where: { $0.id == after.id }) {
                        Text("\(after.mount_path): disponible antes \(storageBytes(before.available_bytes)) · después \(storageBytes(after.available_bytes)) · cambio observado \(observedChange(before: before.available_bytes, after: after.available_bytes))")
                            .font(.callout).textSelection(.enabled)
                    }
                }
                Text("Cambio observado, sin garantía de recuperación: otros procesos y APFS pueden cambiar la capacidad disponible.").font(.callout).foregroundStyle(.secondary)
                if operation.active { Button("Cancelar antes del siguiente objeto") { Task { await storage.cancelOperation() } } }
            }
        }
        .onChange(of: storage.inspectedID) { _, id in if id != nil { onInspect() } }
        .onChange(of: storage.category) { _, _ in storage.selectedIDs = []; storage.plan = nil }
        .onChange(of: storage.showReceipts) { _, visible in storage.selectedIDs = []; if visible { Task { await storage.loadReceipts() } } }
        .task {
            await storage.refreshVolumes()
            var ticks = 0
            while !Task.isCancelled {
                do { try await Task.sleep(nanoseconds: 1_000_000_000) } catch { break }
                guard NSApp.windows.contains(where: { $0.isVisible && !$0.isMiniaturized && $0.occlusionState.contains(.visible) && $0.frame.width >= 900 }) else { continue }
                ticks += 1
                if ticks % 30 == 0 { await storage.refreshVolumes() }
                if storage.scan?.active == true { await storage.pollScan() }
                await storage.pollOperation()
            }
        }
        .sheet(isPresented: Binding(get: { storage.plan != nil }, set: { if !$0 { storage.plan = nil } })) {
            if let plan = storage.plan {
                VStack(alignment: .leading, spacing: 14) {
                    Text(plan.irreversible ? "Confirmar efecto irreversible" : "Revisar traslado a Papelera").font(.title2)
                    ScrollView {
                        VStack(alignment: .leading, spacing: 12) {
                    Text(storageEffectLabel(plan)).textSelection(.enabled)
                    ForEach(plan.objects) { row in Text(row.path ?? row.title).textSelection(.enabled) }
                    Text("Estimación asignada: \(storageBytes(plan.allocation_estimate_bytes))\nLos bloques pueden compartirse mediante APFS. Esta estimación no garantiza capacidad recuperable.")
                    DisclosureGroup("Detalle del servidor") {
                        Text(plan.exact_effect + "\n" + plan.estimate_warning + "\n" + plan.confirmation).font(.callout).textSelection(.enabled)
                    }
                    Text("Vence: " + UIFormat.date(plan.expires_at)).font(.callout)
                    ForEach(plan.blocked_reasons, id: \.self) { Text($0).foregroundStyle(.red) }
                        }.frame(maxWidth: .infinity, alignment: .leading)
                    }.frame(maxHeight: 420)
                    if plan.irreversible { Toggle("Entiendo que esta acción es permanente y no permite deshacer.", isOn: $irreversibleConfirmed) }
                    Text(storageActionLabel(plan)).font(.headline)
                    HStack {
                        Button("Volver", role: .cancel) { storage.plan = nil }
                        Button(storageActionLabel(plan), role: .destructive) { Task { await storage.execute(confirmation: plan.confirmation, irreversibleAcknowledged: irreversibleConfirmed) } }
                            .disabled(plan.isExpired() || !plan.blocked_reasons.isEmpty || (plan.irreversible && !irreversibleConfirmed))
                    }
                }.padding(24).frame(width: 600).onAppear { irreversibleConfirmed = false }
            }
        }
    }
    private func observedChange(before: Int64?, after: Int64?) -> String {
        guard let before, let after else { return "no disponible" }
        let change = after - before
        return (change > 0 ? "+" : change < 0 ? "−" : "") + storageBytes(abs(change))
    }
    private func canReview(_ operation: String) -> Bool {
        !storage.selectedIDs.isEmpty && storage.selectedIDs.count <= 32 && storage.selectedIDs.allSatisfy { id in storage.objects.contains { $0.id == id && $0.supported_operations.contains(operation) } }
    }
    private func selection(_ id: String) -> some View {
        Toggle("Seleccionar", isOn: Binding(get: { storage.selectedIDs.contains(id) }, set: { if $0 { storage.selectedIDs.insert(id) } else { storage.selectedIDs.remove(id) }; storage.plan = nil })).labelsHidden().toggleStyle(.checkbox)
    }
}
struct StorageHistory: View {
    let samples: [StorageSample]
    var body: some View {
        if StorageTime.points(samples).isEmpty {
            Text("Sin muestras de capacidad disponibles. El historial se forma durante la observación visible.").font(.callout).foregroundStyle(.secondary)
        } else {
            Chart(StorageTime.points(samples)) { point in
                LineMark(x: .value("Hora", point.date), y: .value("Disponible", Double(point.available) / 1_073_741_824), series: .value("Observación", point.segment))
                PointMark(x: .value("Hora", point.date), y: .value("Disponible", Double(point.available) / 1_073_741_824))
            }.chartYAxisLabel("GiB disponibles · muestras reales").frame(height: 85)
        }
    }
}
struct StorageInspectorView: View {
    @ObservedObject var storage: StorageStore
    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 18) {
                if let row = storage.inspected {
                    Label(row.title, systemImage: row.kind == "worktree" ? "arrow.triangle.branch" : "folder").font(.title3).textSelection(.enabled)
                    if let source = row.source { Text(storageSourceLabel(source)).font(.callout).foregroundStyle(.secondary).help(source) }
                    if row.kind == "folder", row.entry_type == "directory", row.coverage.status != "unavailable" {
                        Button("Analizar esta carpeta") { Task { await storage.startScan(rootIDs: [row.id]) } }.disabled(storage.loading || storage.scan?.active == true)
                    }
                    Text(row.path ?? "Sin ruta local").font(.callout).textSelection(.enabled)
                    if let path = row.path {
                        HStack {
                            Button("Copiar ruta") { NSPasteboard.general.clearContents(); NSPasteboard.general.setString(path, forType: .string) }
                            Button("Mostrar en Finder") { NSWorkspace.shared.activateFileViewerSelecting([URL(fileURLWithPath: path)]) }
                        }.buttonStyle(.link)
                    }
                    Divider()
                    VStack(spacing: 10) {
                        DetailLine(title: "Asignado", value: storageBytes(row.allocated_bytes))
                        DetailLine(title: "Aparente", value: storageBytes(row.apparent_bytes))
                        DetailLine(title: "Medido", value: UIFormat.date(row.measured_at))
                        DetailLine(title: "Cobertura", value: storageStatusLabel(row.coverage.status))
                    }
                    if !row.protection_reasons.isEmpty {
                        VStack(alignment: .leading, spacing: 8) {
                            Label("Protecciones", systemImage: "lock.shield").font(.headline)
                            ForEach(row.protection_reasons, id: \.self) { Text($0).font(.callout).textSelection(.enabled) }
                        }
                    }
                    DisclosureGroup("Detalle de cobertura") {
                        VStack(alignment: .leading, spacing: 8) {
                            ForEach(row.coverage.reasons, id: \.self) { Text($0) }
                            DetailLine(title: "Entradas procesadas", value: String(row.coverage.processed_entries))
                            DetailLine(title: "Omitidas", value: String(row.coverage.skipped_count))
                            if row.coverage.truncated { Text("Cobertura truncada; la medición es parcial.") }
                            ForEach(row.coverage.pending_roots, id: \.self) { Text("Pendiente: " + $0) }
                        }.font(.callout).textSelection(.enabled).padding(.top, 8)
                    }.font(.callout)
                    if let git = row.git {
                        DisclosureGroup("Comprobación de Git") {
                            VStack(alignment: .leading, spacing: 10) {
                                Text("Ruta registrada").foregroundStyle(.secondary)
                                Text(git.registered_path).textSelection(.enabled)
                                Text("Repositorio común").foregroundStyle(.secondary)
                                Text(git.common_dir).textSelection(.enabled)
                                DetailLine(title: "HEAD", value: git.head ?? "desconocido")
                                DetailLine(title: "Rama", value: git.branch ?? "desconocida")
                                DetailLine(title: "Upstream", value: git.upstream ?? "desconocido")
                                DetailLine(title: "Cobertura de procesos", value: storageStatusLabel(git.process_coverage))
                                DetailLine(title: "Comprobado", value: UIFormat.date(git.checked_at))
                                DetailLine(title: "Worktree principal", value: flag(git.main))
                                DetailLine(title: "Bloqueado", value: flag(git.locked))
                                DetailLine(title: "Existe", value: flag(git.exists))
                                DetailLine(title: "Cambios seguidos", value: flag(git.tracked_changes))
                                DetailLine(title: "Sin seguimiento", value: flag(git.untracked))
                                DetailLine(title: "Archivos ignorados", value: flag(git.ignored))
                                DetailLine(title: "Actividad", value: flag(git.active))
                                DetailLine(title: "Referencia local de respaldo", value: flag(git.backed_by_remote_ref))
                                DetailLine(title: "HEAD separado", value: flag(git.detached))
                                DetailLine(title: "Commits por delante", value: git.ahead.map { String($0) } ?? "desconocido")
                                if let reason = git.prunable_reason { Text("Registro podable: " + reason).textSelection(.enabled) }
                            }.font(.callout).padding(.top, 8)
                        }.font(.callout)
                    }
                    Text("APFS puede compartir bloques. Papelera en el mismo volumen no libera capacidad. La actividad externa puede cambiar después de comprobarla.").font(.callout).foregroundStyle(.secondary)
                } else {
                    ContentUnavailableView("Selecciona una ruta", systemImage: "internaldrive", description: Text("Selecciona una fila para revisar sus medidas, cobertura y bloqueos. Las casillas eligen objetos para una revisión por lotes."))
                }
            }.padding(22)
        }.background(Color(nsColor: .controlBackgroundColor))
    }
    private func flag(_ value: Bool?) -> String { value.map { $0 ? "sí" : "no" } ?? "desconocido" }
}

private func storageSourceLabel(_ source: String) -> String {
    switch source {
    case "filesystem": return "Sistema de archivos"
    case "project_generated": return "Archivos generados del proyecto"
    case "device_simulator_log": return "Registro del simulador"
    case "git_registry": return "Registro de worktrees de Git"
    case "docker_backing_disk": return "Disco de Docker"
    case "recursos_receipt": return "Recibo de Recursos"
    default: return "Origen del inventario"
    }
}

private func storageStatusLabel(_ status: String) -> String {
    switch status {
    case "queued": return "En cola"
    case "running": return "En curso"
    case "complete": return "Completo"
    case "partial": return "Parcial"
    case "cancelled": return "Cancelado"
    case "failed": return "Falló"
    case "unavailable": return "No disponible"
    case "succeeded": return "Completado"
    case "skipped": return "Omitido"
    case "unknown": return "Resultado desconocido"
    case "ready": return "Disponible"
    default: return status
    }
}
private func storageActionLabel(_ plan: StoragePlan) -> String {
    switch plan.operation {
    case "trash_generated": return "Mover a Papelera"
    case "purge_generated": return "Eliminar generados definitivamente"
    case "purge_receipts": return "Eliminar elementos de Papelera"
    case "remove_worktree": return "Retirar worktrees definitivamente"
    default: return plan.confirmation
    }
}
private func storageEffectLabel(_ plan: StoragePlan) -> String {
    switch plan.operation {
    case "trash_generated": return "Mover únicamente las rutas seleccionadas a la Papelera de este volumen. Puedes restaurarlas desde Finder. Este traslado no libera capacidad."
    case "purge_generated": return "Eliminar definitivamente las rutas generadas seleccionadas y todo su contenido, sin pasar por la Papelera. Esta acción no permite restaurarlas ni deshacer la eliminación."
    case "purge_receipts": return "Eliminar definitivamente únicamente los elementos de Papelera identificados por los recibos seleccionados. Esta acción no permite restaurarlos ni deshacer la eliminación."
    case "remove_worktree": return "Retirar definitivamente los worktrees seleccionados mediante Git, sin forzar. Las ramas y el repositorio compartido se conservan. No pasa por la Papelera."
    default: return plan.exact_effect
    }
}
