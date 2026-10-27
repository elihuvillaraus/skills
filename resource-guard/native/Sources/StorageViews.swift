import SwiftUI
import Charts

func storageBytes(_ value: Int64?) -> String { value.map { ByteCountFormatter.string(fromByteCount: $0, countStyle: .binary) } ?? "No disponible" }
struct StorageView: View {
    @ObservedObject var storage: StorageStore
    @State private var irreversibleConfirmed = false
    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            if let error = storage.error { Text(error).foregroundStyle(.red).textSelection(.enabled) }
            ForEach(storage.volumes?.warnings ?? [], id: \.self) { warning in
                Label(warning, systemImage: "exclamationmark.triangle").font(.caption).foregroundStyle(.orange).textSelection(.enabled)
            }
            ForEach(storage.volumes?.volumes ?? []) { volume in
                VStack(alignment: .leading) {
                    Text(volume.mount_path).font(.headline)
                    Text("Disponible: \(storageBytes(volume.available_bytes)) · capacidad: \(storageBytes(volume.total_bytes)) · \(volume.measured_at)").font(.caption)
                    if let reason = volume.reason { Text(reason).foregroundStyle(.secondary) }
                    StorageHistory(samples: storage.volumes?.samples.filter { $0.volume_id == volume.id } ?? [])
                }
            }
            Picker("Categoría", selection: $storage.category) {
                Text("Carpetas").tag("folders"); Text("Desarrollo").tag("development")
                Text("Worktrees").tag("worktrees"); Text("Docker").tag("docker")
            }.pickerStyle(.segmented)
            HStack {
                Menu("Ámbitos (\(storage.rootIDs.count))") {
                    ForEach(storage.volumes?.roots ?? []) { root in
                        Toggle(root.title ?? root.path ?? root.id, isOn: Binding(get: { storage.rootIDs.contains(root.id) }, set: { if $0 { storage.rootIDs.insert(root.id) } else { storage.rootIDs.remove(root.id) } }))
                    }
                }
                Button("Analizar") { Task { await storage.startScan() } }.disabled(storage.loading || storage.scan?.active == true)
                if storage.scan?.active == true { Button("Cancelar análisis") { Task { await storage.cancelScan() } } }
                Spacer()
                Toggle("Recibos de Papelera", isOn: $storage.showReceipts).toggleStyle(.checkbox)
            }
            if let scan = storage.scan {
                Text("\(storageStatusLabel(scan.state)) · \(scan.coverage.processed_entries) entradas · \(storage.objects.count) cargados de \(scan.total_objects) · \(storageStatusLabel(scan.coverage.status))").font(.caption)
                if scan.active { ProgressView().progressViewStyle(.linear) }
                if let root = scan.current_root { Text(root).font(.caption).textSelection(.enabled) }
                if !scan.coverage.reasons.isEmpty || !scan.coverage.pending_roots.isEmpty {
                    DisclosureGroup("Cobertura: \(scan.coverage.reasons.count) avisos · \(scan.coverage.pending_roots.count) rutas pendientes") {
                        ScrollView {
                            Text((scan.coverage.reasons + scan.coverage.pending_roots).joined(separator: "\n"))
                                .font(.caption).foregroundStyle(.secondary).textSelection(.enabled)
                                .frame(maxWidth: .infinity, alignment: .leading)
                        }.frame(maxHeight: 90)
                    }.font(.caption)
                }
            }
            HStack {
                TextField("Buscar en todos los objetos cargados", text: $storage.search)
                Toggle("Mayor tamaño primero", isOn: $storage.largestFirst)
            }
            if storage.showReceipts {
                List(storage.receipts) { receipt in
                    HStack {
                        selection(receipt.id)
                        VStack(alignment: .leading) { Text(receipt.original_path); Text(receipt.actual_trash_path).font(.caption); Text(storageStatusLabel(receipt.status)).font(.caption) }.textSelection(.enabled)
                    }
                }
                Button("Revisar eliminación permanente…", role: .destructive) { Task { await storage.review("purge_receipts") } }.disabled(storage.selectedIDs.isEmpty)
            } else {
                Text("\(storage.rows.count) visibles de \(storage.objects.count) cargados").font(.caption).foregroundStyle(.secondary)
                List(storage.rows) { row in
                    HStack(alignment: .top) {
                        selection(row.id)
                        Image(systemName: (row.kind == "file" || row.entry_type == "regular_file") ? "doc" : row.kind == "folder" ? "folder" : row.kind == "worktree" ? "arrow.triangle.branch" : row.kind.hasPrefix("docker_") ? "shippingbox" : "hammer").foregroundStyle(.secondary)
                        Button { storage.inspectedID = row.id } label: {
                            VStack(alignment: .leading) { Text(row.title); Text(row.path ?? "Sin ruta local").font(.caption).foregroundStyle(.secondary) }
                        }.buttonStyle(.borderless)
                            .accessibilityLabel("Inspeccionar \(row.title)")
                        Spacer()
                        VStack(alignment: .trailing) { Text(storageBytes(row.allocated_bytes)); Text(storageStatusLabel(row.coverage.status)).font(.caption).foregroundStyle(.secondary) }
                    }.padding(.vertical, 3)
                }
                VStack(alignment: .leading, spacing: 6) {
                    Button("Revisar traslado a Papelera…") { Task { await storage.review("trash_generated") } }.disabled(!canReview("trash_generated"))
                    Button("Eliminar generados definitivamente…", role: .destructive) { Task { await storage.review("purge_generated") } }.disabled(!canReview("purge_generated"))
                    Button("Revisar retirada de worktree…") { Task { await storage.review("remove_worktree") } }.disabled(!canReview("remove_worktree"))
                }
            }
            if let operation = storage.operation {
                Text("Operación \(operation.operation_id): \(storageStatusLabel(operation.state))").font(.headline)
                DisclosureGroup("Resultados (\(operation.results.count))") {
                    ScrollView {
                        VStack(alignment: .leading, spacing: 8) {
                ForEach(operation.results) { result in
                    VStack(alignment: .leading) {
                        Text("\(result.path): \(operation.active && result.status == "failed" && result.reason == nil ? "En curso" : storageStatusLabel(result.status))" + (result.reason.map { " · " + $0 } ?? "")).font(.caption).textSelection(.enabled)
                        if let path = result.recovery_path {
                            Text("Ruta de recuperación: \(path)").font(.caption).textSelection(.enabled)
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
                            .font(.caption).textSelection(.enabled)
                    }
                }
                Text("Cambio observado, sin garantía de recuperación: otros procesos y APFS pueden cambiar la capacidad disponible.").font(.caption).foregroundStyle(.secondary)
                if operation.active { Button("Cancelar antes del siguiente objeto") { Task { await storage.cancelOperation() } } }
            }
        }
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
                        Text(plan.exact_effect + "\n" + plan.estimate_warning + "\n" + plan.confirmation).font(.caption).textSelection(.enabled)
                    }
                    Text("Vence: \(plan.expires_at)").font(.caption)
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
        Chart(StorageTime.points(samples)) { point in
            LineMark(x: .value("Hora", point.date), y: .value("Disponible", Double(point.available) / 1_073_741_824), series: .value("Observación", point.segment))
            PointMark(x: .value("Hora", point.date), y: .value("Disponible", Double(point.available) / 1_073_741_824))
        }.chartYAxisLabel("GiB disponibles · muestras reales").frame(height: 70)
    }
}
struct StorageInspectorView: View {
    @ObservedObject var storage: StorageStore
    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 12) {
                if let row = storage.inspected {
                    Text(row.title).font(.title2)
                    if let source = row.source { Text(storageSourceLabel(source)).font(.caption).foregroundStyle(.secondary).help(source) }
                    if row.kind == "folder", row.entry_type == "directory", row.coverage.status != "unavailable" {
                        Button("Analizar esta carpeta") { Task { await storage.startScan(rootIDs: [row.id]) } }.disabled(storage.loading || storage.scan?.active == true)
                    }
                    Text(row.path ?? "Sin ruta local").textSelection(.enabled)
                    if let path = row.path { Button("Mostrar en Finder") { NSWorkspace.shared.activateFileViewerSelecting([URL(fileURLWithPath: path)]) } }
                    Text("Asignado: \(storageBytes(row.allocated_bytes))\nAparente: \(storageBytes(row.apparent_bytes))\nMedido: \(row.measured_at)")
                    Text("Cobertura: \(storageStatusLabel(row.coverage.status))\n\(row.coverage.reasons.joined(separator: "\n"))")
                    ForEach(row.protection_reasons, id: \.self) { Text($0).foregroundStyle(.orange) }
                    if let git = row.git {
                        Text("Registro: \(git.registered_path)\nRepositorio común: \(git.common_dir)\nHEAD: \(git.head ?? "desconocido")\nRama: \(git.branch ?? "desconocida")\nUpstream: \(git.upstream ?? "desconocido")\nProceso: \(storageStatusLabel(git.process_coverage))\nComprobado: \(git.checked_at ?? "no disponible")").textSelection(.enabled)
                        Text("Principal: \(git.main ? "sí" : "no") · bloqueado: \(git.locked ? "sí" : "no")\nExiste: \(flag(git.exists))\nCambios: \(flag(git.tracked_changes)) · sin seguimiento: \(flag(git.untracked)) · ignorados: \(flag(git.ignored))\nActividad: \(flag(git.active)) · respaldado por referencia local: \(flag(git.backed_by_remote_ref))")
                    }
                    Text("APFS puede compartir bloques. Papelera en el mismo volumen no libera capacidad. La actividad externa puede cambiar después de comprobarla.").font(.caption).foregroundStyle(.secondary)
                } else { Text("Selecciona una ruta para revisar cobertura y bloqueos.").foregroundStyle(.secondary) }
            }.padding(20)
        }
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
