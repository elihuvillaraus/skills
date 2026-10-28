import XCTest
import Foundation
@testable import Recursos

final class ProjectPresentationTests: XCTestCase {
    private func project(_ json: String) throws -> ProjectRecord {
        try JSONDecoder().decode(ProjectRecord.self, from: Data(json.utf8))
    }

    func testSearchReachesNameCanonicalRepositoryAndProvider() throws {
        let value = try project(#"{"id":"a","name":"Budget app","canonical_path":"/work/finance","repository_path":"/repositories/accounting","providers":["Codex"]}"#)
        XCTAssertTrue(value.matchesProjectSearch("Budget"))
        XCTAssertTrue(value.matchesProjectSearch("FINANCE"))
        XCTAssertTrue(value.matchesProjectSearch("accounting"))
        XCTAssertTrue(value.matchesProjectSearch("Codex"))
        XCTAssertTrue(value.matchesProjectSearch(""))
        XCTAssertFalse(value.matchesProjectSearch("unrelated"))
    }

    func testSortableMetricsKeepMissingValuesDistinctFromMeasuredZero() throws {
        let missing = try project(#"{"id":"missing"}"#)
        let zero = try project(#"{"id":"zero","own_cpu":0,"rss_bytes":0,"process_count":0}"#)
        let busy = try project(#"{"id":"busy","own_cpu":40,"rss_bytes":1000,"process_count":8}"#)
        XCTAssertEqual([missing, zero, busy].sorted(using: KeyPathComparator(\ProjectRecord.sortableCPU, order: .reverse)).map(\.id), ["busy", "zero", "missing"])
        XCTAssertLessThan(missing.sortableMemory, zero.sortableMemory)
        XCTAssertLessThan(missing.sortableProcessCount, zero.sortableProcessCount)
    }

    func testRootSharedAndUnknownOriginsStayDistinct() throws {
        let root = try project(#"{"id":"root","canonical_path":"/"}"#)
        let shared = try project(#"{"id":"shared","name":"Compartido"}"#)
        let unknown = try project(#"{"id":"unknown","name":"Origen desconocido"}"#)
        XCTAssertEqual(root.presentationSymbol, "folder")
        XCTAssertFalse(root.presentationTitle.isEmpty)
        XCTAssertNotEqual(root.presentationTitle, unknown.presentationTitle)
        XCTAssertEqual(shared.presentationSymbol, "person.2")
        XCTAssertEqual(shared.presentationTitle, "Compartido")
        XCTAssertEqual(unknown.presentationSymbol, "questionmark.folder")
        XCTAssertEqual(unknown.presentationTitle, "Origen desconocido")
    }
}
