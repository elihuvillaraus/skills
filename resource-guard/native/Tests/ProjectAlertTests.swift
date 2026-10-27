import XCTest
import SwiftUI
@testable import Recursos
final class ProjectAlertTests: XCTestCase {
    func testOriginRetainsCanonicalPathAndUnknownReason() throws {
        let origin = try JSONDecoder().decode(OriginEvidence.self, from: Data(#"{"status":"unknown","reason":"not_collected_budget"}"#.utf8))
        XCTAssertEqual(origin.label, "Origen desconocido")
        XCTAssertEqual(origin.reason, "not_collected_budget")
    }
    func testKnownOriginPreservesCanonicalAndOriginalFolder() throws {
        let origin = try JSONDecoder().decode(OriginEvidence.self, from: Data(#"{"status":"known","canonical_path":"/work/repo","cwd":"/work/link","observed_at":123}"#.utf8))
        XCTAssertEqual(origin.label, "/work/repo")
        XCTAssertEqual(origin.cwd, "/work/link")
        XCTAssertEqual(origin.finderPath, "/work/repo")
        let unknown = try JSONDecoder().decode(OriginEvidence.self, from: Data(#"{"status":"unknown","display_name":"Desconocido"}"#.utf8))
        XCTAssertNil(unknown.finderPath)
    }
    func testAlertSubjectDistinguishesPIDFolderAndMissingIdentity() throws {
        let alert = try JSONDecoder().decode(AlertRecord.self, from: Data(#"{"id":"age:123","episode":"run","identity":{"pid":123,"start":"same"}}"#.utf8))
        let process = try JSONDecoder().decode(ProcessRecord.self, from: Data(#"{"pid":123,"cpu":0,"rss_bytes":0,"age":"2 jours","start":"same","name":"node","origin":{"status":"known","canonical_path":"/work/repo"}}"#.utf8))
        XCTAssertEqual(alert.subjectDescription(process: process), "node · PID 123 · /work/repo · antigüedad 2 jours")
        XCTAssertTrue(alert.subjectDescription(process: nil).contains("PID 123"))
        XCTAssertTrue(alert.subjectDescription(process: nil).contains("no disponible"))
    }
    #if DEBUG
    func testCaptureAppearanceExplicitlyOverridesAndRestoresSystemScheme() {
        XCTAssertEqual(CaptureCoordinator.colorScheme(for: .darkAqua), .dark)
        XCTAssertEqual(CaptureCoordinator.colorScheme(for: .aqua), .light)
        XCTAssertEqual(CaptureCoordinator.colorScheme(for: .accessibilityHighContrastDarkAqua), .dark)
        XCTAssertNil(CaptureCoordinator.colorScheme(for: nil))
    }
    #endif
    func testPreferenceWarningDecodesWithoutBreakingOldSnapshots() throws {
        let base: [String: Any] = ["timestamp": 1, "system": ["cores": 1, "load": [], "total_bytes": 0, "used_bytes": 0, "compressed_bytes": 0, "swap_bytes": 0], "jobs": [], "claude": [], "browsers": [], "tests": [], "simulators": [], "processes": []]
        let old = try JSONDecoder().decode(Snapshot.self, from: JSONSerialization.data(withJSONObject: base))
        XCTAssertNil(old.alert_preferences_warning)
        var warned = base
        warned["alert_preferences_warning"] = "Archivo de preferencias inválido; se usan valores predeterminados."
        let next = try JSONDecoder().decode(Snapshot.self, from: JSONSerialization.data(withJSONObject: warned))
        XCTAssertEqual(next.alert_preferences_warning, warned["alert_preferences_warning"] as? String)
    }
    func testProjectOwnCPUDoesNotRequireMeasuredCPU() throws {
        let project = try JSONDecoder().decode(ProjectRecord.self, from: Data(#"{"id":"unknown","name":"Origen desconocido","identities":[],"own_cpu":null,"rss_bytes":100,"measured_count":0,"process_count":1}"#.utf8))
        XCTAssertNil(project.own_cpu)
        XCTAssertEqual(project.measured_count, 0)
    }
    func testObservationEpochChangesOnlyAtBoundary() {
        var epoch = ObservationEpoch()
        XCTAssertNil(epoch.header)
        epoch.update(observing: true)
        let first = epoch.header
        epoch.update(observing: true)
        XCTAssertEqual(first, epoch.header)
        epoch.update(observing: false)
        XCTAssertNil(epoch.header)
        epoch.update(observing: true)
        XCTAssertNotEqual(first, epoch.header)
        epoch.reset()
        XCTAssertNotEqual(first, epoch.header)
    }
}
