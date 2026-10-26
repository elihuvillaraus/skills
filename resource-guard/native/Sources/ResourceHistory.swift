import Foundation

enum ResourceHistory {
    static func recent(_ samples: [CPUSample], now: Date, seconds: TimeInterval = 120) -> [CPUSample] {
        samples.filter { $0.date >= now.addingTimeInterval(-seconds) && $0.date <= now && $0.value.isFinite }
    }
    static func append(value: Double?, timestamp: Double, to samples: inout [CPUSample], breakBefore: Bool = false) {
        guard let value, value.isFinite, timestamp.isFinite else { return }
        let date = Date(timeIntervalSince1970: timestamp)
        guard samples.last.map({ date > $0.date }) ?? true else { return }
        let previous = samples.last
        let gap = breakBefore || previous.map { date.timeIntervalSince($0.date) > 24 } == true
        let segment = (previous?.segment ?? 0) + (previous != nil && gap ? 1 : 0)
        samples.append(CPUSample(date: date, value: value, segment: segment))
        if samples.count > 90 { samples.removeFirst(samples.count - 90) }
    }
}
