import Foundation
import SwiftUI

@MainActor final class StorageStore: ObservableObject {
    typealias Transport = (String, [String: Any]?) async throws -> Data
    private let transport: Transport
    @Published var volumes: StorageVolumes?
    @Published var scan: StorageScan?
    @Published var objects: [StorageObject] = []
    @Published var selectedIDs: Set<String> = []
    @Published var inspectedID: String?
    @Published var rootIDs: Set<String> = []
    @Published var category = "folders"
    @Published var search = ""
    @Published var largestFirst = true
    @Published var loading = false
    @Published var error: String?
    @Published var plan: StoragePlan?
    @Published var operation: StorageOperation?
    @Published var receipts: [StorageReceipt] = []
    @Published var showReceipts = false
    private var receiptHandle: String?
    init(transport: @escaping Transport) { self.transport = transport }
    nonisolated static func filtered(_ rows: [StorageObject], category: String, search: String, largestFirst: Bool) -> [StorageObject] {
        rows.filter { row in
            let match = category == "folders" ? (!row.kind.hasPrefix("docker_") && (["folder", "file"].contains(row.kind) || row.entry_type == "regular_file")) : category == "development" ? row.kind == "generated" : category == "worktrees" ? row.kind == "worktree" : row.kind.hasPrefix("docker_")
            return match && (search.isEmpty || (row.title + " " + (row.path ?? "")).localizedCaseInsensitiveContains(search))
        }.sorted { a, b in
            if a.allocated_bytes == b.allocated_bytes { return a.id < b.id }
            guard let av = a.allocated_bytes else { return false }; guard let bv = b.allocated_bytes else { return true }
            return largestFirst ? av > bv : av < bv
        }
    }
    var rows: [StorageObject] { Self.filtered(objects, category: category, search: search, largestFirst: largestFirst) }
    var inspected: StorageObject? { objects.first { $0.id == inspectedID } }
    func read<T: Decodable>(_ path: String, _ payload: [String: Any]? = nil) async throws -> T {
        try JSONDecoder().decode(T.self, from: await transport(path, payload))
    }
    func refreshVolumes() async { do { volumes = try await read("/api/storage/volumes"); error = nil } catch { self.error = error.localizedDescription } }
    func startScan(rootIDs requestedRoots: [String]? = nil) async {
        guard !loading, scan?.active != true else { return }
        selectedIDs = []; plan = nil; objects = []; loading = true
        defer { loading = false }
        do {
            scan = try await read("/api/storage/scans", ["root_ids": requestedRoots ?? Array(rootIDs).sorted(), "categories": [category]])
            await pollScan()
        } catch { self.error = error.localizedDescription }
    }
    func pollScan() async {
        guard let id = scan?.scan_id else { return }
        do {
            var next: Int? = 0; var all: [StorageObject] = []; var offsets: Set<Int> = []
            while let offset = next {
                guard offsets.insert(offset).inserted, offsets.count <= 51 else { throw EngineError.message("Paginación incompleta; vuelve a consultar.") }
                let page: StorageScan = try await read("/api/storage/scan?id=\(id)&offset=\(offset)&limit=200")
                guard page.scan_id == id else { throw EngineError.message("El análisis cambió durante la consulta.") }
                scan = page; all.append(contentsOf: page.objects); next = page.next_offset
                objects = all
            }
            error = nil
        } catch { self.error = error.localizedDescription }
    }
    func cancelScan() async { guard let id = scan?.scan_id else { return }; do { scan = try await read("/api/storage/cancel", ["scan_id": id]) } catch { self.error = error.localizedDescription } }
    func loadReceipts() async {
        do {
            var offset: Int? = 0; var all: [StorageReceipt] = []; var seen: Set<Int> = []
            while let current = offset {
                guard seen.insert(current).inserted, seen.count <= 51 else { throw EngineError.message("Recibos incompletos.") }
                let page: StorageReceipts = try await read("/api/storage/trash?offset=\(current)&limit=200")
                receiptHandle = page.inventory_id; all += page.receipts; offset = page.next_offset
            }
            receipts = all
        } catch { self.error = error.localizedDescription }
    }
    func review(_ action: String) async {
        guard !selectedIDs.isEmpty, selectedIDs.count <= 32, let handle = action == "purge_receipts" ? receiptHandle : scan?.scan_id else { return }
        plan = nil
        do { plan = try await read("/api/storage/plans", ["scan_id": handle, "object_ids": Array(selectedIDs).sorted(), "operation": action]) }
        catch { self.error = error.localizedDescription }
    }
    func execute(confirmation: String, irreversibleAcknowledged: Bool = false) async {
        guard let plan, !plan.isExpired(), plan.blocked_reasons.isEmpty, (!plan.irreversible || irreversibleAcknowledged), confirmation == plan.confirmation else { return }
        do {
            var payload: [String: Any] = ["plan_id": plan.plan_id, "nonce": plan.nonce, "confirmation": confirmation]
            if plan.operation == "purge_generated" { payload["irreversible_acknowledged"] = irreversibleAcknowledged }
            operation = try await read("/api/storage/execute", payload)
            self.plan = nil; selectedIDs = []; await refreshVolumes()
        } catch { self.error = error.localizedDescription }
    }
    func pollOperation() async {
        guard let id = operation?.operation_id, operation?.active == true else { return }
        do { operation = try await read("/api/storage/operation?id=\(id)"); if operation?.active == false { await refreshVolumes(); await loadReceipts() } }
        catch { self.error = error.localizedDescription }
    }
    func cancelOperation() async {
        guard let id = operation?.operation_id else { return }
        do { operation = try await read("/api/storage/cancel-operation", ["operation_id": id]) } catch { self.error = error.localizedDescription }
    }
}
