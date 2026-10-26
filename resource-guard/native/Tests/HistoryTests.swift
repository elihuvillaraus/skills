import XCTest
@testable import Recursos

final class HistoryTests: XCTestCase {
    func testHistoryRejectsDuplicateAndOutOfOrderObservations() {
        var samples: [CPUSample] = []
        ResourceHistory.append(value: 30, timestamp: 100, to: &samples)
        ResourceHistory.append(value: 50, timestamp: 100, to: &samples)
        ResourceHistory.append(value: 60, timestamp: 99, to: &samples)
        XCTAssertEqual(samples.count, 1)
        XCTAssertEqual(samples.first?.value, 30)
    }

    func testHistoryBreaksAcrossMissingReadingsAndLongGaps() {
        var samples: [CPUSample] = []
        ResourceHistory.append(value: 30, timestamp: 100, to: &samples)
        ResourceHistory.append(value: nil, timestamp: 108, to: &samples)
        XCTAssertEqual(samples.count, 1)
        ResourceHistory.append(value: 40, timestamp: 116, to: &samples, breakBefore: true)
        ResourceHistory.append(value: 50, timestamp: 150, to: &samples)
        XCTAssertEqual(samples.map(\.segment), [0, 1, 2])
        ResourceHistory.append(value: 60, timestamp: 158, to: &samples, breakBefore: true)
        XCTAssertEqual(samples.last?.segment, 3)
    }

    func testHistoryIsBoundedAndRejectsNonfiniteValues() {
        var samples: [CPUSample] = []
        for i in 0..<100 { ResourceHistory.append(value: Double(i), timestamp: Double(i), to: &samples) }
        XCTAssertEqual(samples.count, 90)
        ResourceHistory.append(value: .nan, timestamp: 101, to: &samples)
        ResourceHistory.append(value: .infinity, timestamp: 102, to: &samples)
        XCTAssertEqual(samples.count, 90)
        XCTAssertEqual(samples.last?.date, Date(timeIntervalSince1970: 99))
    }
}
