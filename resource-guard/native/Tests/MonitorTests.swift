import XCTest
@testable import Recursos

final class MonitorTests: XCTestCase {
    private let now = 1_800_000_000.0

    func testSnapshotWithoutCapacityRemainsDecodable() throws {
        let json = #"{"timestamp":1800000000,"system":{"cores":8,"load":[1,2,3],"total_bytes":100,"used_bytes":20,"compressed_bytes":2,"swap_bytes":0},"jobs":[],"claude":[],"browsers":[],"tests":[],"simulators":[],"processes":[]}"#
        let snapshot = try JSONDecoder().decode(Snapshot.self, from: Data(json.utf8))
        XCTAssertNil(snapshot.capacity)
    }

    func testCooperativeExecutionStatusesAreTerminalAndLocalized() throws {
        for (status, expected) in [("deferred", "Pospuesta"), ("cleanup_failed", "Limpieza sin confirmar")] {
            let json = """
            {"id":"abc123abc123","project":"FitAI","status":"\(status)","created":1800000000,"display_command":"swift test","cwd":"/project"}
            """
            let job = try JSONDecoder().decode(JobRecord.self, from: Data(json.utf8))
            XCTAssertFalse(job.isActive)
            XCTAssertEqual(job.statusLabel, expected)
        }
    }

    func testCapacityAllowsOnlyFreshConsistentAllow() throws {
        let record = try capacity(#"{"version":1,"measured_at":1799999990,"decision":"allow","can_start":true,"reasons":[]}"#)
        XCTAssertEqual(CapacityPresentation.make(record: record, now: now, paused: false, failed: false).title, "Capacidad para otra tarea")

        let contradiction = try capacity(#"{"version":1,"measured_at":1799999990,"decision":"allow","can_start":false,"reasons":[]}"#)
        XCTAssertEqual(CapacityPresentation.make(record: contradiction, now: now, paused: false, failed: false).title, "Capacidad sin lectura")
    }

    func testCapacityDeferAndUnknownReasonsArePreserved() throws {
        let deferRecord = try capacity(#"{"version":1,"measured_at":1799999990,"decision":"defer","can_start":false,"reasons":["presión alta"]}"#)
        let deferred = CapacityPresentation.make(record: deferRecord, now: now, paused: false, failed: false)
        XCTAssertEqual(deferred.title, "Posponer trabajo pesado")
        XCTAssertEqual(deferred.reasons, ["presión alta"])

        let unknown = try capacity(#"{"version":2,"measured_at":1799999990,"decision":"allow","can_start":true,"reasons":[]}"#)
        XCTAssertEqual(CapacityPresentation.make(record: unknown, now: now, paused: false, failed: false).title, "Capacidad sin lectura")
    }

    func testCapacityCannotAppearCurrentWhenPausedFailedFutureOrStale() throws {
        let record = try capacity(#"{"version":1,"measured_at":1799999990,"decision":"allow","can_start":true,"reasons":[]}"#)
        XCTAssertEqual(CapacityPresentation.make(record: record, now: now, paused: true, failed: false).title, "Capacidad sin lectura")
        XCTAssertEqual(CapacityPresentation.make(record: record, now: now, paused: false, failed: true).title, "Capacidad sin lectura")
        let future = try capacity(#"{"version":1,"measured_at":1800000001,"decision":"allow","can_start":true,"reasons":[]}"#)
        XCTAssertEqual(CapacityPresentation.make(record: future, now: now, paused: false, failed: false).title, "Capacidad sin lectura")
        let stale = try capacity(#"{"version":1,"measured_at":1799999976,"decision":"allow","can_start":true,"reasons":[]}"#)
        XCTAssertEqual(CapacityPresentation.make(record: stale, now: now, paused: false, failed: false).title, "Capacidad sin lectura")
    }

    func testCoreBarsRequireFreshSuccessfulIntervalAndKeepUnknownAsUnknown() throws {
        let fresh = try system(#"{"cores":2,"load":[],"total_bytes":0,"used_bytes":0,"compressed_bytes":0,"swap_bytes":0,"per_core":[24,null],"per_core_measurement":{"status":"ok","measured_at":1799999990,"interval_start":1799999988,"interval_end":1799999990,"duration_seconds":2}}"#)
        let bars = CoreActivityPresentation.bars(system: fresh, now: now, paused: false, failed: false)
        XCTAssertEqual(bars.map(\.value), [24, nil])

        XCTAssertTrue(CoreActivityPresentation.bars(system: fresh, now: now, paused: true, failed: false).allSatisfy { $0.value == nil })
        XCTAssertTrue(CoreActivityPresentation.bars(system: fresh, now: now, paused: false, failed: true).allSatisfy { $0.value == nil })
        let stale = try system(#"{"cores":1,"load":[],"total_bytes":0,"used_bytes":0,"compressed_bytes":0,"swap_bytes":0,"per_core":[0],"per_core_measurement":{"status":"ok","measured_at":1799999976,"interval_start":1799999974,"interval_end":1799999976,"duration_seconds":2}}"#)
        XCTAssertNil(CoreActivityPresentation.bars(system: stale, now: now, paused: false, failed: false).first?.value)
        let failed = try system(#"{"cores":1,"load":[],"total_bytes":0,"used_bytes":0,"compressed_bytes":0,"swap_bytes":0,"per_core":[0],"per_core_measurement":{"status":"error","measured_at":1800000000,"interval_start":1799999998,"interval_end":1800000000,"duration_seconds":2,"reason":"sensor"}}"#)
        XCTAssertNil(CoreActivityPresentation.bars(system: failed, now: now, paused: false, failed: false).first?.value)
    }

    private func capacity(_ json: String) throws -> CapacityRecord {
        try JSONDecoder().decode(CapacityRecord.self, from: Data(json.utf8))
    }

    private func system(_ json: String) throws -> SystemState {
        try JSONDecoder().decode(SystemState.self, from: Data(json.utf8))
    }
}
