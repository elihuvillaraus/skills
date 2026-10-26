import XCTest
@testable import Recursos

final class SemanticTests: XCTestCase {
    let now = Date(timeIntervalSince1970: 100)
    func pressure(_ status: String = "ok", _ level: String = "critical") throws -> MemoryPressure {
        try JSONDecoder().decode(MemoryPressure.self, from: Data("{\"status\":\"\(status)\",\"level\":\"\(level)\",\"raw_value\":4,\"source\":\"kernel\",\"measured_at\":100}".utf8))
    }
    func testPressureMappingRequiresSuccessfulKnownReading() throws {
        for (level, expected) in [("normal", ResourceSeverity.success), ("warning", .attention), ("critical", .critical)] {
            XCTAssertEqual(ResourceSemantics.memory(pressure: try pressure("ok", level), observedAt: now, now: now, paused: false, refreshFailed: false).severity, expected)
        }
        for item in [try pressure("future", "normal"), try pressure("ok", "future"), try pressure("error", "normal")] {
            let result = ResourceSemantics.memory(pressure: item, observedAt: now, now: now, paused: false, refreshFailed: false)
            XCTAssertEqual(result.severity, .neutral)
            XCTAssertEqual(result.freshness, .unavailable)
        }
    }
    func testCriticalPausedAndFailureKeepHistoricalSeverity() throws {
        let p = try pressure()
        let paused = ResourceSemantics.memory(pressure: p, observedAt: now, now: now, paused: true, refreshFailed: true)
        XCTAssertEqual(paused.severity, .critical)
        XCTAssertEqual(paused.freshness, .paused)
        XCTAssertTrue(paused.reason.contains("histórica"))
        XCTAssertEqual(ResourceSemantics.memory(pressure: p, observedAt: now, now: now, paused: false, refreshFailed: true).freshness, .stale)
    }
    func testFreshnessBoundaryFutureClockAndRecovery() {
        func sample(_ timestamp: Double) -> ResourcePresentation {
            ResourceSemantics.workload(value: 999, observedAt: Date(timeIntervalSince1970: timestamp), now: now, paused: false, refreshFailed: false)
        }
        XCTAssertEqual(sample(76).freshness, .stale)
        XCTAssertEqual(sample(76.001).freshness, .live)
        XCTAssertEqual(sample(101).freshness, .live)
        XCTAssertEqual(sample(101.001).freshness, .stale)
        XCTAssertEqual(sample(100).severity, .information)
        XCTAssertEqual(sample(100).freshness, .live)
        for value in [Double.nan, .infinity, -1] {
            XCTAssertEqual(ResourceSemantics.workload(value: value, observedAt: now, now: now, paused: false, refreshFailed: false).freshness, .unavailable)
        }
        XCTAssertEqual(ResourceSemantics.workload(value: nil, observedAt: nil, now: now, paused: true, refreshFailed: false).freshness, .unavailable)
    }
    func testJobsHaveSharedExplicitSemantics() {
        for (status, expected) in [("passed", ResourceSeverity.success), ("running", .information), ("queued", .information), ("failed", .critical), ("timed_out", .critical), ("cancelled", .neutral), ("abandoned", .neutral), ("new", .neutral)] {
            let result = ResourceSemantics.job(status: status)
            XCTAssertEqual(result.severity, expected)
            XCTAssertFalse(result.reason.isEmpty)
            XCTAssertFalse(result.symbol.isEmpty)
        }
    }
    func testOptionalSchemaAndUnknownStatusesDecode() throws {
        let process = try JSONDecoder().decode(ProcessRecord.self, from: Data(#"{"pid":1,"cpu":0,"rss_bytes":0,"age":"0","family":"compiler","cpu_status":"future","interval_start":null,"uid":501}"#.utf8))
        XCTAssertEqual(process.family, "compiler")
        XCTAssertEqual(process.uid, 501)
        XCTAssertNil(process.interval_start)
        let old = try JSONDecoder().decode(SystemState.self, from: Data(#"{"cores":8,"load":[],"total_bytes":1,"used_bytes":0,"compressed_bytes":0,"swap_bytes":0}"#.utf8))
        XCTAssertNil(old.memory_pressure)
        XCTAssertNil(old.memory)
        XCTAssertNil(old.cpu_breakdown)
    }
}
