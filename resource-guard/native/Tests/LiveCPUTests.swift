import XCTest
@testable import Recursos

final class LiveCPUTests: XCTestCase {
    private func sample(value: Double = 26, time: Double = 100, duration: Double = 2, status: String = "ok") -> LiveCPURecord {
        LiveCPURecord(cpu_percent: value, cpu_breakdown: CPUBreakdown(status: status, source: "host_statistics", measured_at: time, user_percent: 14, system_percent: 12, idle_percent: 74, interval_start: time - duration, interval_end: time, duration_seconds: duration))
    }

    func testBarShowsCurrentCPUWithoutMemoryHealthSymbol() {
        let record = sample()
        XCTAssertEqual(record.barLabel(now: Date(timeIntervalSince1970: 102), paused: false), "CPU 26%")
        XCTAssertEqual(record.value(now: Date(timeIntervalSince1970: 102)), 26)
        XCTAssertEqual(record.barLabel(now: Date(timeIntervalSince1970: 102), paused: true), "CPU · pausa")
    }

    func testStaleOrInvalidSamplesNeverAppearAsCurrentNumbers() {
        let now = Date(timeIntervalSince1970: 100)
        for record in [sample(time: 76), sample(time: 102), sample(time: -1), sample(value: .nan), sample(value: 101), sample(duration: 0), sample(duration: 0.001), sample(duration: 32_767), sample(status: "unavailable")] {
            XCTAssertNil(record.value(now: now))
            XCTAssertEqual(record.barLabel(now: now, paused: false), "CPU —")
        }
    }

    func testResumeRejectsWindowStartedBeforeResume() {
        let record = sample(time: 100)
        XCTAssertNil(record.value(now: Date(timeIntervalSince1970: 100), notBefore: 99))
        XCTAssertEqual(record.value(now: Date(timeIntervalSince1970: 100), notBefore: 98), 26)
    }

    func testGraphWindowExcludesOvernightSamplesAndFutureValues() {
        let points = [CPUSample(date: Date(timeIntervalSince1970: 1), value: 99.7), CPUSample(date: Date(timeIntervalSince1970: 9_950), value: 26), CPUSample(date: Date(timeIntervalSince1970: 10_100), value: 90)]
        let visible = ResourceHistory.recent(points, now: Date(timeIntervalSince1970: 10_000))
        XCTAssertEqual(visible.count, 1)
        XCTAssertEqual(visible.first?.value, 26)
    }
}
