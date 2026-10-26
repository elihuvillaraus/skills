import Foundation

struct LiveCPURecord: Decodable {
    let cpu_percent: Double?
    let cpu_breakdown: CPUBreakdown

    func value(now: Date, notBefore: Double = 0) -> Double? {
        guard cpu_breakdown.status == "ok", let value = cpu_percent, value.isFinite, (0...100).contains(value),
              let timestamp = cpu_breakdown.measured_at, timestamp.isFinite, timestamp > 0,
              let start = cpu_breakdown.interval_start, start.isFinite, start > 0, start >= notBefore,
              let end = cpu_breakdown.interval_end, end.isFinite, end >= start,
              let duration = cpu_breakdown.duration_seconds, duration.isFinite, (1...24).contains(duration),
              abs(end - start - duration) < 0.1,
              now.timeIntervalSince1970 - timestamp < 24, timestamp - now.timeIntervalSince1970 <= 1 else { return nil }
        return value
    }

    func barLabel(now: Date, paused: Bool, notBefore: Double = 0) -> String {
        if paused { return "CPU · pausa" }
        return value(now: now, notBefore: notBefore).map { "CPU " + Format.percent($0) } ?? "CPU —"
    }
}
