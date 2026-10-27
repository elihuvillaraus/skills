import XCTest
@testable import Recursos
final class StorageTests: XCTestCase {
    func testUnknownBytesRemainUnknownAndAllPagesSearchable() throws {
        let row = try JSONDecoder().decode(StorageObject.self, from: Data(#"{"id":"server-id","kind":"folder","path":"/exact/path","title":"needle","parent_id":null,"volume_id":null,"allocated_bytes":null,"apparent_bytes":0,"measured_at":"now","coverage":{"status":"partial","processed_entries":1,"pending_roots":[],"skipped_count":1,"reasons":["permission denied"],"truncated":false},"protection_reasons":["protected"],"supported_operations":[],"git":null}"#.utf8))
        XCTAssertNil(row.allocated_bytes)
        XCTAssertEqual(row.apparent_bytes, 0)
        XCTAssertTrue(StorageStore.filtered([row], category: "folders", search: "exact/path", largestFirst: true).contains { $0.id == "server-id" })
    }
    @MainActor func testNoCleanupPreselection() {
        let store = StorageStore { _, _ in Data() }
        XCTAssertTrue(store.selectedIDs.isEmpty)
        XCTAssertNil(store.plan)
    }

    @MainActor func testFetchesEveryPageAndKeepsSearchAcrossPages() async throws {
        var requests: [String] = []
        let store = StorageStore { path, _ in
            requests.append(path)
            let offset = path.contains("offset=200") ? 200 : 0
            let object: [String: Any] = ["id": offset == 0 ? "first" : "last", "kind": "folder", "title": offset == 0 ? "first" : "last needle", "path": "/exact/\(offset)", "allocated_bytes": offset, "apparent_bytes": offset, "measured_at": "now", "coverage": ["status": "complete", "processed_entries": 1, "pending_roots": [], "skipped_count": 0, "reasons": [], "truncated": false], "protection_reasons": [], "supported_operations": []]
            return try JSONSerialization.data(withJSONObject: ["scan_id": "opaque", "state": "complete", "started_at": "now", "coverage": ["status": "complete", "processed_entries": 2, "pending_roots": [], "skipped_count": 0, "reasons": [], "truncated": false], "total_objects": 2, "objects": path == "/api/storage/scans" ? [] : [object], "offset": offset, "next_offset": offset == 0 ? 200 : NSNull()])
        }
        await store.startScan()
        XCTAssertEqual(store.objects.map(\.id), ["first", "last"])
        store.search = "needle"
        XCTAssertEqual(store.rows.map(\.id), ["last"])
        XCTAssertTrue(requests.contains { $0.contains("offset=200") })
        XCTAssertTrue(store.selectedIDs.isEmpty)
    }
    func testAllScanStatesAndFailedOperationDecode() throws {
        for state in ["queued", "running", "complete", "partial", "cancelled", "failed"] {
            let data = try JSONSerialization.data(withJSONObject: ["scan_id": "opaque", "state": state, "started_at": "now", "coverage": ["status": "partial", "processed_entries": 0, "pending_roots": ["protected"], "skipped_count": 1, "reasons": ["permission"], "truncated": false], "total_objects": 0, "objects": [], "offset": 0])
            let scan = try JSONDecoder().decode(StorageScan.self, from: data)
            XCTAssertEqual(scan.active, ["queued", "running"].contains(state))
        }
        let operation = try JSONDecoder().decode(StorageOperation.self, from: Data(#"{"operation_id":"opaque","state":"failed","results":[{"object_id":"id","path":"/exact","status":"failed","reason":"identity changed"}],"volumes_before":[],"volumes_after":[]}"#.utf8))
        XCTAssertEqual(operation.results.first?.reason, "identity changed")
        XCTAssertFalse(operation.active)
    }

    @MainActor func testLargeFileAppearsInFoldersWithExactPathAndNoSelection() throws {
        let row = try JSONDecoder().decode(StorageObject.self, from: Data(#"{"id":"file-server-id","kind":"file","path":"/private/var/folders/user/T/device-simulator.log","title":"device-simulator.log","allocated_bytes":19327352832,"apparent_bytes":19327352832,"measured_at":"now","coverage":{"status":"complete","processed_entries":1,"pending_roots":[],"skipped_count":0,"reasons":[],"truncated":false},"protection_reasons":["activity review required"],"supported_operations":[],"git":null}"#.utf8))
        let store = StorageStore { _, _ in Data() }
        store.objects = [row]
        store.search = "device-simulator.log"
        XCTAssertEqual(store.rows.first?.id, "file-server-id")
        XCTAssertEqual(store.rows.first?.path, "/private/var/folders/user/T/device-simulator.log")
        XCTAssertEqual(store.rows.first?.allocated_bytes, 19327352832)
        XCTAssertTrue(store.selectedIDs.isEmpty)
        XCTAssertTrue(row.supported_operations.isEmpty)
    }

    func testVolumePersistenceWarningsRemainVisibleToView() throws {
        let response = try JSONDecoder().decode(StorageVolumes.self, from: Data(#"{"volumes":[],"samples":[],"roots":[],"warnings":["Historial corrupto; no se pudo persistir: ENOSPC"]}"#.utf8))
        XCTAssertEqual(response.warnings, ["Historial corrupto; no se pudo persistir: ENOSPC"])
    }
    @MainActor func testExpansionSendsOnlySelectedOpaqueFolderID() async throws {
        var submitted: [String: Any]?
        let store = StorageStore { path, payload in
            if path == "/api/storage/scans" { submitted = payload }
            return try JSONSerialization.data(withJSONObject: ["scan_id": "opaque", "state": "complete", "started_at": "now", "coverage": ["status": "partial", "processed_entries": 0, "pending_roots": ["bounded"], "skipped_count": 0, "reasons": [], "truncated": false], "total_objects": 0, "objects": [], "offset": 0])
        }
        store.rootIDs = ["unrelated-menu-root"]
        await store.startScan(rootIDs: ["selected-server-folder-id"])
        XCTAssertEqual(submitted?["root_ids"] as? [String], ["selected-server-folder-id"])
        XCTAssertEqual(submitted?["categories"] as? [String], ["folders"])
        XCTAssertFalse(String(describing: submitted).contains("/private/"))
        XCTAssertTrue(store.selectedIDs.isEmpty)
        XCTAssertEqual(store.scan?.coverage.status, "partial")
    }

    func testActualBackendFractionalTimestampsAndHistoryGaps() throws {
        XCTAssertNotNil(StorageTime.date("2026-10-27T12:34:56.123456Z"))
        XCTAssertNotNil(StorageTime.date("2026-10-27T12:34:56Z"))
        let samples = try JSONDecoder().decode([StorageSample].self, from: Data(#"[{"volume_id":"v","measured_at":"2026-10-27T12:34:56.123456Z","available_bytes":100,"total_bytes":200,"break_before":true},{"volume_id":"v","measured_at":"2026-10-27T12:35:26.123456Z","available_bytes":90,"total_bytes":200,"break_before":false},{"volume_id":"v","measured_at":"2026-10-27T12:38:26.123456Z","available_bytes":80,"total_bytes":200,"break_before":true},{"volume_id":"v","measured_at":"2026-10-27T12:38:56.123456Z","available_bytes":null,"total_bytes":200,"break_before":false},{"volume_id":"v","measured_at":"2026-10-27T12:39:26.123456Z","available_bytes":70,"total_bytes":200,"break_before":false}]"#.utf8))
        let points = StorageTime.points(samples)
        XCTAssertEqual(points.count, 4)
        XCTAssertEqual(points[0].segment, points[1].segment)
        XCTAssertNotEqual(points[1].segment, points[2].segment)
        XCTAssertNotEqual(points[2].segment, points[3].segment)
    }

    func testPlanDeadlineUsesSameFractionalParserAndFailsClosed() throws {
        for expiry in ["2026-10-27T12:34:56.123456Z", "2026-10-27T12:34:56Z", "invalid"] {
            let data = try JSONSerialization.data(withJSONObject: ["plan_id": "p", "nonce": "n", "operation": "trash_generated", "expires_at": expiry, "objects": [], "exact_effect": "exact", "irreversible": false, "estimate_warning": "shared blocks", "confirmation": "confirm", "blocked_reasons": []])
            let plan = try JSONDecoder().decode(StoragePlan.self, from: data)
            XCTAssertEqual(plan.isExpired(at: StorageTime.date("2026-10-27T12:34:00Z")!), expiry == "invalid")
            XCTAssertTrue(plan.isExpired(at: StorageTime.date("2026-10-27T12:35:00Z")!))
        }
    }

    @MainActor func testActualGeneratedSimulatorLogPayloadAppearsInFolders() throws {
        let row = try JSONDecoder().decode(StorageObject.self, from: Data(#"{"id":"simulator-log-server-id","kind":"generated","entry_type":"regular_file","source":"device_simulator_log","path":"/private/var/folders/user/T/device-simulator5558622061216318514.log","title":"device-simulator5558622061216318514.log","allocated_bytes":19327352832,"apparent_bytes":19327352832,"measured_at":"2026-10-27T12:34:56.123456Z","coverage":{"status":"complete","processed_entries":1,"pending_roots":[],"skipped_count":0,"reasons":[],"truncated":false},"protection_reasons":[],"supported_operations":["trash_generated"],"git":null}"#.utf8))
        let store = StorageStore { _, _ in Data() }
        store.objects = [row]
        XCTAssertEqual(store.rows.map(\.id), ["simulator-log-server-id"])
        store.category = "development"
        XCTAssertEqual(store.rows.map(\.id), ["simulator-log-server-id"])
        XCTAssertTrue(store.selectedIDs.isEmpty)
        XCTAssertEqual(row.entry_type, "regular_file")
    }

    @MainActor func testPermanentGeneratedRequiresExplicitAcknowledgmentAndExactPayload() async throws {
        var executePayloads: [[String: Any]] = []
        let store = StorageStore { path, payload in
            if path == "/api/storage/execute", let payload { executePayloads.append(payload) }
            if path == "/api/storage/volumes" { return Data(#"{"volumes":[],"samples":[],"roots":[],"warnings":[]}"#.utf8) }
            return Data(#"{"operation_id":"op","state":"complete","results":[],"volumes_before":[],"volumes_after":[]}"#.utf8)
        }
        let plan = try JSONDecoder().decode(StoragePlan.self, from: Data(#"{"plan_id":"exact-plan","nonce":"exact-nonce","operation":"purge_generated","expires_at":"2099-10-27T12:34:56.123456Z","objects":[],"exact_effect":"permanent exact fixture","irreversible":true,"confirmation":"Eliminar generados definitivamente","estimate_warning":"shared blocks","blocked_reasons":[]}"#.utf8))
        store.plan = plan
        await store.execute(confirmation: plan.confirmation, irreversibleAcknowledged: false)
        XCTAssertTrue(executePayloads.isEmpty)
        XCTAssertNotNil(store.plan)
        await store.execute(confirmation: plan.confirmation, irreversibleAcknowledged: true)
        XCTAssertEqual(executePayloads.count, 1)
        XCTAssertEqual(executePayloads.first?["plan_id"] as? String, "exact-plan")
        XCTAssertEqual(executePayloads.first?["nonce"] as? String, "exact-nonce")
        XCTAssertEqual(executePayloads.first?["irreversible_acknowledged"] as? Bool, true)
        XCTAssertTrue(store.selectedIDs.isEmpty)
    }

    @MainActor func testExistingOperationsNeverReceivePermanentGeneratedAcknowledgmentKey() async throws {
        for action in ["trash_generated", "purge_receipts", "remove_worktree"] {
            var submitted: [String: Any]?
            let store = StorageStore { path, payload in
                if path == "/api/storage/execute" { submitted = payload }
                if path == "/api/storage/volumes" { return Data(#"{"volumes":[],"samples":[],"roots":[]}"#.utf8) }
                return Data(#"{"operation_id":"op","state":"complete","results":[],"volumes_before":[],"volumes_after":[]}"#.utf8)
            }
            let data = try JSONSerialization.data(withJSONObject: ["plan_id": "p", "nonce": "n", "operation": action, "expires_at": "2099-10-27T12:34:56.123456Z", "objects": [], "exact_effect": "exact", "irreversible": action != "trash_generated", "confirmation": "confirm", "estimate_warning": "shared blocks", "blocked_reasons": []])
            store.plan = try JSONDecoder().decode(StoragePlan.self, from: data)
            await store.execute(confirmation: "confirm", irreversibleAcknowledged: true)
            XCTAssertEqual(Set(submitted?.keys.map { $0 } ?? []), Set(["plan_id", "nonce", "confirmation"]))
            XCTAssertNil(submitted?["irreversible_acknowledged"])
        }
    }
}
