import XCTest
@testable import Recursos

final class ModelTests: XCTestCase {
    private func process(_ extra: String = "") throws -> ProcessRecord {
        let json = """
        {"pid":123,"ppid":1,"cpu":178.5,"rss_bytes":104857600,"age":"02:12","start":"Sun Oct 25 03:00:00 2026","command":"node /project/node_modules/.bin/vitest run","cwd":"/project","project":"FitAI"\(extra)}
        """
        return try JSONDecoder().decode(ProcessRecord.self, from: Data(json.utf8))
    }

    func testExternalTestCancellationPreservesPIDAndIdentity() throws {
        let row = ResourceRow(process: try process(), section: .tests)
        XCTAssertEqual(row.actionTitle, "Cancelar prueba")
        XCTAssertEqual(row.actionPayload?["kind"] as? String, "test")
        XCTAssertEqual(row.actionPayload?["pid"] as? Int, 123)
        XCTAssertEqual(row.actionPayload?["start"] as? String, "Sun Oct 25 03:00:00 2026")
        XCTAssertEqual(row.cpu, 178.5, "Process CPU counts cores and must not be clamped at 100%.")
    }

    func testUnidentifiedProcessAndSystemDiagnosticsHaveNoDestructiveAction() throws {
        XCTAssertNil(ResourceRow(process: try process(), section: .claude).actionPayload)
        XCTAssertNil(ResourceRow(process: try process(), section: .diagnostics).actionPayload)
    }

    func testActiveMaestroBlocksSimulatorAndDiagnosticShutdown() throws {
        let device = try JSONDecoder().decode(SimulatorRecord.self, from: Data("""
        {"name":"iPhone","udid":"8AD926A5-5F39-4C80-BEBF-1EA8FF10537F","runtime":"iOS","active_test":true}
        """.utf8))
        XCTAssertNil(ResourceRow(simulator: device).actionPayload)
        let record = try process(",\"device_udid\":\"8AD926A5-5F39-4C80-BEBF-1EA8FF10537F\",\"active_test\":true")
        XCTAssertNil(ResourceRow(process: record, section: .diagnostics).actionPayload)
    }

    func testIdleSimulatorDiagnosticTargetsDeviceRatherThanServicePID() throws {
        let record = try process(",\"source\":\"iPhone 18 Pro Max\",\"device_udid\":\"8AD926A5-5F39-4C80-BEBF-1EA8FF10537F\",\"active_test\":false")
        let row = ResourceRow(process: record, section: .diagnostics)
        XCTAssertEqual(row.actionPayload?["kind"] as? String, "simulator")
        XCTAssertEqual(row.actionPayload?["udid"] as? String, "8AD926A5-5F39-4C80-BEBF-1EA8FF10537F")
        XCTAssertNil(row.actionPayload?["pid"])
    }

    func testFinishedJobsCannotBeCancelledAndFailedResultsStayFailed() throws {
        let job = try JSONDecoder().decode(JobRecord.self, from: Data("""
        {"id":"abc123abc123","project":"FitAI","status":"failed","created":1792900000,"display_command":"vitest run","cwd":"/project","child_pid":123,"exit_code":7}
        """.utf8))
        let row = ResourceRow(job: job)
        XCTAssertFalse(job.isActive)
        XCTAssertEqual(row.status, "Falló")
        XCTAssertNil(row.actionPayload)
        XCTAssertNil(row.actionTitle)
        XCTAssertEqual(job.exit_code, 7)
    }

    func testSearchMatchesProjectCommandAndPID() throws {
        let row = ResourceRow(process: try process(), section: .tests)
        XCTAssertTrue(row.matches("fitai"))
        XCTAssertTrue(row.matches("123"))
        XCTAssertTrue(row.matches("vitest"))
        XCTAssertFalse(row.matches("another-project"))
    }
    func testCapacityUsesLiveCoreCountWithoutClampingProcessCPU() {
        XCTAssertEqual(CPUCapacity.equivalents(384.3), 3.843, accuracy: 0.0001)
        XCTAssertEqual(CPUCapacity.percent(384.3, cores: 18), 21.35, accuracy: 0.001)
        XCTAssertEqual(CPUCapacity.percent(384.3, cores: 8), 48.0375, accuracy: 0.001)
        XCTAssertEqual(CPUCapacity.percent(100, cores: 0), 0)
    }

    func testAgentOwnAndChildCPUAreIndependent() throws {
        let record = try process(",\"provider\":\"Codex\",\"own_cpu\":12,\"children_cpu\":166.5,\"tree_cpu\":178.5,\"activity\":\"Actividad medida\"")
        XCTAssertEqual(record.provider, "Codex")
        XCTAssertEqual(record.own_cpu, 12)
        XCTAssertEqual(record.children_cpu, 166.5)
        XCTAssertEqual(ResourceRow(process: record, section: .agents).cpu, 178.5)
    }

    func testAgentChildActionKeepsBothIdentities() throws {
        let action = ActionPayload(kind: "agent-child", pid: 42, start: "child-start", owner_pid: 10, owner_start: "owner-start")
        let encoded = try JSONEncoder().encode(action)
        let decoded = try JSONDecoder().decode(ActionPayload.self, from: encoded)
        XCTAssertEqual(decoded.dictionary["pid"] as? Int, 42)
        XCTAssertEqual(decoded.dictionary["start"] as? String, "child-start")
        XCTAssertEqual(decoded.dictionary["owner_pid"] as? Int, 10)
        XCTAssertEqual(decoded.dictionary["owner_start"] as? String, "owner-start")
        XCTAssertNil(decoded.dictionary["udid"])
    }

    func testUnavailableGPUIsDistinctFromMeasuredZero() throws {
        let absent = try JSONDecoder().decode(GPUMetric.self, from: Data(#"{"percent":null,"status":"Unavailable"}"#.utf8))
        let idle = try JSONDecoder().decode(GPUMetric.self, from: Data(#"{"percent":0,"status":"Measured"}"#.utf8))
        XCTAssertNil(absent.percent)
        XCTAssertEqual(idle.percent, 0)
    }

    func testPIDReuseChangesSelectionIdentity() throws {
        let first = try process()
        let replacement = try JSONDecoder().decode(ProcessRecord.self, from: Data(#"{"pid":123,"cpu":0,"rss_bytes":0,"age":"00:01","start":"different"}"#.utf8))
        XCTAssertNotEqual(ResourceRow(process: first, section: .agents).id, ResourceRow(process: replacement, section: .agents).id)
    }

}
