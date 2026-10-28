import Foundation
struct DockerInventory: Decodable {
    var status: String?; var measured_at: Double?; var context: String?; var containers: [ContainerRecord]?
    var images: [ImageFinding]?; var truncated: Bool?; var reason: String?
}
struct ContainerRecord: Decodable, Identifiable {
    let id: String; var name: String?; var state: String?; var created_at: String?; var started_at: String?; var finished_at: String?
    var compose_project: String?; var compose_service: String?; var compose_working_dir: String?; var compose_config_files: String?
    var project_id: String?; var ownership_status: String?; var source: String?; var cpu_percent: Double?; var memory_bytes: Int64?
    var stats_measured_at: Double?; var accounting_domain: String?
    var uptime_seconds: Double?; var writable_bytes: Int64?; var rootfs_bytes: Int64?
    var disk_status: String?; var disk_reason: String?; var mounts: [DockerMount]?; var networks: [DockerNetwork]?; var activity: DockerActivity?
}
struct ImageFinding: Decodable, Identifiable { let id: String; var created_at: String?; var size_bytes: Int64?; var kind: String?; var reason: String? }
struct DockerCoverage: Decodable { let complete: Bool; let reasons: [String] }
struct DockerMount: Decodable { var type: String?; var name: String?; var destination: String?; var read_write: Bool? }
struct DockerNetwork: Decodable { var id: String?; var name: String? }
enum DockerAction: String, Decodable { case stop, restart, start, project_down }
enum DockerStepAction: String, Decodable { case start, stop, restart, remove_container, remove_network }
enum DockerOutcome: String, Decodable { case pending, succeeded, already_absent, already_stopped, blocked, failed, unknown }
enum DockerOperationState: String, Decodable { case queued, running, completed, partial, failed, unknown }
struct DockerStep: Decodable { let action: DockerStepAction; var intent_at: Double?; let outcome: DockerOutcome; var verified_at: Double?; var error_code: String? }
struct DockerTarget: Decodable, Identifiable {
    let kind: String; let id: String; var name: String?; var created_at: String?; var started_at: String?; var state: String?
    var compose_project: String?; var compose_service: String?; var writable_bytes: Int64?; var mounts: [DockerMount]?; let steps: [DockerStep]
}
struct DockerRetained: Decodable { var id: String?; var name: String?; var reason: String? }
struct DockerPlan: Decodable, Identifiable {
    let plan_id: String; var id: String { plan_id }; let operation: DockerAction; let created_at: Double; let expires_at: Double
    let nonce: String; let confirmation: String; let effect: String; let requires_irreversible_acknowledgement: Bool
    let targets: [DockerTarget]; let retained_volumes: [DockerRetained]; let retained_images: [DockerRetained]; let retained_networks: [DockerRetained]
    let coverage: DockerCoverage; let warnings: [String]
    func isExpired(at now: Double = Date().timeIntervalSince1970) -> Bool { !expires_at.isFinite || expires_at <= now }
}
struct DockerOperation: Decodable {
    let operation_id: String; let plan_id: String; let operation: DockerAction; let state: DockerOperationState; let active: Bool
    var started_at: Double?; var finished_at: Double?; let targets: [DockerTarget]; let warnings: [String]; let reinspection_required: Bool
}
struct DockerDetail: Decodable { let status: String; var measured_at: Double?; var daemon_id: String?; var container: ContainerRecord?; let coverage: DockerCoverage }
struct DockerDiskContainer: Decodable, Identifiable { let id: String; var writable_bytes: Int64?; var rootfs_bytes: Int64?; var disk_status: String?; var disk_reason: String? }
struct DockerDiskVolume: Decodable { let name: String; var size_bytes: Int64?; var links: Int?; var status: String? }
struct DockerDiskImage: Decodable, Identifiable { let id: String; var size_bytes: Int64?; var shared_bytes: Int64?; var unique_bytes: Int64?; var status: String? }
struct DockerDisk: Decodable {
    let status: String; let active: Bool; var measured_at: Double?; let containers: [DockerDiskContainer]; let volumes: [DockerDiskVolume]; let images: [DockerDiskImage]
    var docker_backing_bytes: Int64?; var docker_backing_logical_bytes: Int64?; let coverage: DockerCoverage
}
enum DockerActivityClass: String, Decodable { case insufficient, active, quiet_candidate, stopped_review }
struct DockerActivitySample: Decodable {
    var measured_at: Double?; var cpu_percent: Double?; var memory_bytes: Int64?; var network_rx_bytes: Int64?; var network_tx_bytes: Int64?; var block_read_bytes: Int64?; var block_write_bytes: Int64?
}
enum DockerActivityCoverage: Decodable {
    case label(String), detail(DockerCoverage)
    init(from decoder: Decoder) throws {
        let value = try decoder.singleValueContainer()
        if let text = try? value.decode(String.self) { self = .label(text) }
        else { self = .detail(try value.decode(DockerCoverage.self)) }
    }
}
struct DockerActivity: Decodable {
    let classification: DockerActivityClass; var observed_seconds: Double?; var sample_count: Int?; var measured_at: Double?
    var coverage: DockerActivityCoverage?; var reasons: [String]?; var samples: [DockerActivitySample]?
}
extension ContainerRecord {
    func retainingCurrentStats(from inventory: ContainerRecord?, detailMeasuredAt: Double?, inventoryMeasuredAt: Double?) -> ContainerRecord {
        guard let inventory, inventory.id == id else { return self }
        let detailNewer = detailMeasuredAt.map { detailTime in
            detailTime.isFinite && inventoryMeasuredAt.map { $0.isFinite && detailTime > $0 } == true
        } == true
        guard inventory.state == state, let started_at, started_at == inventory.started_at else {
            return detailNewer ? self : inventory
        }
        var result = self
        if let activity = inventory.activity { result.activity = activity }
        result.uptime_seconds = detailNewer ? uptime_seconds ?? inventory.uptime_seconds : inventory.uptime_seconds ?? uptime_seconds
        let inventoryStatsNewer = (inventory.stats_measured_at ?? inventoryMeasuredAt ?? 0) > (stats_measured_at ?? detailMeasuredAt ?? 0)
        if inventoryStatsNewer || cpu_percent == nil {
            result.cpu_percent = inventory.cpu_percent
            result.memory_bytes = inventory.memory_bytes
            result.stats_measured_at = inventory.stats_measured_at
        }
        return result
    }
    var displayName: String { name ?? id }
    var stateLabel: String { ["running":"Activo", "exited":"Detenido", "created":"Sin iniciar", "paused":"Pausado", "restarting":"Reiniciando", "removing":"Retirando", "dead":"Inactivo"][state ?? ""] ?? "Desconocido" }
    var stateSymbol: String { state == "running" ? "play.circle.fill" : state == "exited" || state == "created" ? "stop.circle" : "questionmark.circle" }
    var canStart: Bool { ["created", "exited"].contains(state ?? "") }
    var canStop: Bool { state == "running" }
    var canRestart: Bool { canStart || canStop }
    var reviewLabel: String {
        switch activity?.classification {
        case .active: return "Actividad observada"
        case .quiet_candidate: return "Actividad baja observada"
        case .stopped_review: return "Revisar retención"
        default: return canStart || state == "dead" ? "Detenido · revisar retención" : "Observación insuficiente"
        }
    }
}
