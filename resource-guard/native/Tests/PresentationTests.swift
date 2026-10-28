import XCTest
@testable import Recursos

final class PresentationTests: XCTestCase {
    func testSameDiskBytesUseTheSameScaleAcrossDockerAndStorage() {
        for bytes: Int64? in [nil, 0, 1_000_000_000, 1_073_741_824, 291_770_000_000] {
            XCTAssertEqual(DockerDisplay.bytes(bytes), storageBytes(bytes), "The same measured disk bytes must not change scale between screens")
        }
    }
    func testProjectNamesAndHomePrefixKeepExactIdentity() {
        let home = FileManager.default.homeDirectoryForCurrentUser.path
        XCTAssertEqual(UIFormat.pathTitle("/"), "Carpeta raíz (/)")
        XCTAssertEqual(UIFormat.pathTitle(home + "/Docs/SaaS/fitai"), "fitai")
        XCTAssertEqual(UIFormat.pathTitle(nil, fallback: "Compartido"), "Compartido")
        XCTAssertEqual(UIFormat.compactPath(home + "/Docs/SaaS/fitai"), "~/Docs/SaaS/fitai")
        XCTAssertEqual(UIFormat.compactPath(home + "-otro/Docs"), home + "-otro/Docs")
        XCTAssertEqual(UIFormat.compactPath(nil), "Sin carpeta identificada")
    }

    func testDatesAcceptActualBackendFractionsWithoutShowingRawISO() {
        let first = UIFormat.date("2026-10-28T06:09:28.123456Z")
        XCTAssertNotEqual(first, "No disponible")
        XCTAssertFalse(first.contains("T06:"))
        XCTAssertEqual(UIFormat.date("2026-10-28T06:09:28Z"), first)
        XCTAssertEqual(UIFormat.date("invalid"), "No disponible")
        XCTAssertEqual(UIFormat.date("0001-01-01T00:00:00Z"), "No disponible")
        XCTAssertEqual(UIFormat.date(Double.nan), "No disponible")
    }

    func testDurationDoesNotTurnMissingOrInvalidIntoZero() {
        XCTAssertEqual(UIFormat.duration(nil), "No disponible")
        XCTAssertEqual(UIFormat.duration(-1), "No disponible")
        XCTAssertEqual(UIFormat.duration(.infinity), "No disponible")
        XCTAssertEqual(UIFormat.duration(.greatestFiniteMagnitude), "No disponible")
        XCTAssertEqual(UIFormat.duration(0), "0 s")
        XCTAssertEqual(UIFormat.duration(90), "1 min 30 s")
        XCTAssertEqual(UIFormat.duration(90000), "1 d 1 h")
    }

    func testContextualInspectorAndFooterNeverConfuseDockerWithHostCPU() {
        XCTAssertFalse(InspectorPolicy.supports(.hardware))
        XCTAssertTrue(InspectorPolicy.supports(.docker))
        XCTAssertTrue(InspectorPolicy.supports(.projects))
        XCTAssertTrue(InspectorPolicy.footer(.docker).contains("contenedor"))
        XCTAssertFalse(InspectorPolicy.footer(.docker).contains("100%"))
        XCTAssertTrue(InspectorPolicy.footer(.storage).contains("asignados"))
    }
}
