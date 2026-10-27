import Foundation
struct ProcessIdentity: Codable, Hashable { let pid: Int; let start: String }
struct OriginEvidence: Decodable, Hashable {
    var status: String?; var cwd: String?; var canonical_path: String?; var project_id: String?
    var display_name: String?; var source: String?; var observed_at: Double?; var reason: String?
    var finderPath: String? { guard status == "known", let path = canonical_path ?? cwd, path.hasPrefix("/") else { return nil }; return path }
    var label: String { status == "known" ? (canonical_path ?? cwd ?? display_name ?? "Origen desconocido") : status == "shared" ? "Compartido" : "Origen desconocido" }
}
struct ProjectRecord: Decodable, Identifiable {
    let id: String; var name: String?; var canonical_path: String?; var repository_path: String?
    var identities: [ProcessIdentity]?; var session_identities: [ProcessIdentity]?; var providers: [String]?
    var own_cpu: Double?; var core_equivalents: Double?; var rss_bytes: Int64?; var measured_count: Int?; var process_count: Int?
    var interval_start: Double?; var interval_end: Double?; var intervals_equal: Bool?; var limitations: [String]?
}
struct AlertRecord: Decodable, Identifiable {
    let id: String; let episode: String; var kind: String?; var subject_id: String?; var title: String?
    var evidence: [String]?; var measured_at: Double?; var observed_seconds: Double?; var coverage: String?
    var confidence: String?; var review_action: String?; var identity: ProcessIdentity?; var snoozed_until: Double?; var acknowledged: Bool?
}
extension AlertRecord {
    func subjectProcess(in processes: [ProcessRecord]) -> ProcessRecord? {
        guard let identity else { return nil }
        return processes.first { $0.pid == identity.pid && $0.start == identity.start }
    }
    func subjectDescription(process: ProcessRecord?) -> String {
        if let identity {
            guard let process, process.pid == identity.pid, process.start == identity.start else { return "PID \(identity.pid) · identidad actual no disponible" }
            return [process.name ?? process.provider ?? "Proceso", "PID \(identity.pid)", process.origin?.label ?? process.cwd ?? "Origen desconocido", "antigüedad " + process.age].joined(separator: " · ")
        }
        return subject_id ?? "Identidad del aviso no disponible: " + id
    }
}
struct AlertSettings: Codable, Equatable {
    var version = 1; var age_seconds = 86400.0; var low_cpu_percent = 1.0
    var low_cpu_seconds = 900.0; var max_gap_seconds = 24.0; var enabled = true
    var dictionary: [String: Any] { (try? JSONSerialization.jsonObject(with: JSONEncoder().encode(self))) as? [String: Any] ?? [:] }
}
struct DockerInventory: Decodable {
    var status: String?; var measured_at: Double?; var context: String?; var containers: [ContainerRecord]?
    var images: [ImageFinding]?; var truncated: Bool?; var reason: String?
}
struct ContainerRecord: Decodable, Identifiable {
    let id: String; var name: String?; var state: String?; var created_at: String?; var started_at: String?; var finished_at: String?
    var compose_project: String?; var compose_service: String?; var compose_working_dir: String?; var compose_config_files: String?
    var project_id: String?; var ownership_status: String?; var source: String?; var cpu_percent: Double?; var memory_bytes: Int64?
    var stats_measured_at: Double?; var accounting_domain: String?
}
struct ImageFinding: Decodable, Identifiable { let id: String; var created_at: String?; var size_bytes: Int64?; var kind: String?; var reason: String? }
struct ObservationEpoch {
    private(set) var header: String?
    mutating func update(observing: Bool) { if observing { if header == nil { header = UUID().uuidString } } else { header = nil } }
    mutating func reset() { header = header == nil ? nil : UUID().uuidString }
}

struct OriginCoverage: Decodable {
    var eligible_count: Int?; var queried_count: Int?; var cached_count: Int?; var known_count: Int?; var unknown_count: Int?
    var queued_count: Int?; var pending_count: Int?; var truncated: Bool?; var measured_at: Double?; var max_identities: Int?
}
