import Foundation

enum Section: String, CaseIterable, Identifiable {
    case overview = "Resumen", tests = "Pruebas", claude = "Claude", browsers = "Playwright"
    case agents = "Agentes", hardware = "Hardware"
    case storage = "Almacenamiento"
    case projects = "Proyectos", alerts = "Alertas", docker = "Docker"
    case simulators = "Simuladores", diagnostics = "Diagnósticos", processes = "Procesos"
    var id: String { rawValue }
    var symbol: String {
        switch self {
        case .overview: return "chart.xyaxis.line"
        case .storage: return "internaldrive"
        case .projects: return "folder"
        case .alerts: return "bell"
        case .docker: return "shippingbox"
        case .agents: return "terminal"
        case .hardware: return "gauge.with.dots.needle.50percent"
        case .tests: return "testtube.2"
        case .claude: return "bubble.left.and.bubble.right"
        case .browsers: return "globe"
        case .simulators: return "iphone"
        case .diagnostics: return "stethoscope"
        case .processes: return "cpu"
        }
    }
    var title: String {
        switch self {
        case .overview: return "La carga de tu Mac"
        case .storage: return "Almacenamiento del Mac"
        case .projects: return "Proyectos y carpetas"
        case .alerts: return "Revisar con evidencia"
        case .docker: return "Contenedores de Docker"
        case .agents: return "Sesiones de agentes"
        case .hardware: return "Capacidad y hardware"
        case .tests: return "Pruebas y cola"
        case .claude: return "Sesiones de Claude"
        case .browsers: return "Navegadores de automatización"
        case .simulators: return "Simuladores de iOS"
        case .diagnostics: return "Diagnósticos por origen"
        case .processes: return "Procesos con mayor consumo"
        }
    }
    var detail: String {
        switch self {
        case .overview: return "Identifica el origen del consumo antes de actuar."
        case .storage: return "Analiza rutas concretas. Los bloques asignados no equivalen a espacio recuperable exclusivo."
        case .projects: return "Compara carpetas y abre sus procesos para revisar el origen del consumo."
        case .alerts: return "Mientras Recursos está visible. CPU baja no prueba abandono."
        case .docker: return "Compara actividad, disco y estado. Revisa cada acción antes de aplicarla."
        case .agents: return "Proveedor, proyecto y consumo propio frente a sus procesos hijos."
        case .hardware: return "Lecturas por núcleo y GPU global. Los grupos describen el hardware."
        case .tests: return "Una ejecución administrada a la vez. Las demás esperan su turno."
        case .claude: return "Proyecto, terminal y consumo de cada sesión abierta."
        case .browsers: return "Selecciona una sesión para ver su origen y cerrarla."
        case .simulators: return "Comprueba las pruebas activas antes de apagar un dispositivo."
        case .diagnostics: return "Una instancia por simulador puede ser normal. Revisa qué dispositivo consume."
        case .processes: return "CPU del equipo y núcleos equivalentes. La RAM muestra memoria residente."
        }
    }
}

struct SystemState: Decodable {
    var cpu_percent: Double?
    let cores: Int
    let load: [Double]
    let total_bytes: Int64
    let used_bytes: Int64
    let compressed_bytes: Int64
    let swap_bytes: Int64
    let per_core: [Double?]?
    let core_groups: [CoreGroup]?
    let gpu: GPUMetric?
    let measurement: String?
    var measured_at: Double? = nil
    var per_core_measurement: CoreMeasurement? = nil
    var memory_pressure: MemoryPressure? = nil
    var memory: MemoryMetric? = nil
    var cpu_breakdown: CPUBreakdown? = nil
}
struct CoreGroup: Decodable { let name: String; let cores: Int }
struct GPUMetric: Decodable { let percent: Double?; let status: String }

struct CoreMeasurement: Decodable {
    let status: String
    let measured_at: Double?
    let interval_start: Double?
    let interval_end: Double?
    let duration_seconds: Double?
    let reason: String?
}

struct CapacityRecord: Decodable {
    let version: Int
    let measured_at: Double
    let decision: String
    let can_start: Bool
    let reasons: [String]
}

enum CPUCapacity {
    static func equivalents(_ cpu: Double) -> Double { cpu / 100 }
    static func percent(_ cpu: Double, cores: Int) -> Double { cores > 0 ? cpu / Double(cores) : 0 }
}

struct ProcessRecord: Decodable, Hashable {
    let pid: Int
    let ppid: Int?
    let cpu: Double
    let rss_bytes: Int64
    let age: String
    let start: String?
    let command: String?
    let cwd: String?
    let project: String?
    let tree_cpu: Double?
    let tree_rss_bytes: Int64?
    let name: String?
    let tty: String?
    let session_id: String?
    let session: String?
    let source: String?
    let device_udid: String?
    let active_test: Bool?
    let provider: String?
    let own_cpu: Double?
    let children_cpu: Double?
    let cpu_seconds: Double?
    let cpu_method: String?
    let observed_seconds: Double?
    let observed_since: Double?
    let last_cpu_activity: Double?
    let measured_at: Double?
    let activity: String?
    let descendants: [ProcessChild]?
    let ports: [String]?
    var descendants_truncated: Bool? = nil
    var descendant_count: Int? = nil
    let can_stop: Bool?
    let action_blocked_reason: String?
    var family: String? = nil
    var cpu_status: String? = nil
    var cpu_reason: String? = nil
    var interval_start: Double? = nil
    var interval_end: Double? = nil
    var uid: Int? = nil
    var origin: OriginEvidence? = nil
}
struct ProcessChild: Decodable, Hashable, Identifiable {
    var id: String { "\(pid)-\(start)" }
    let pid: Int
    let ppid: Int
    let start: String
    let name: String
    let cpu: Double
    let rss_bytes: Int64
    let age: String
    let state: String
    let command: String?
    let cpu_method: String?
    let ports: [String]?
    let can_stop: Bool?
    let action_blocked_reason: String?
}
struct ActionPayload: Codable, Hashable {
    var kind: String
    var id: String? = nil
    var pid: Int? = nil
    var start: String? = nil
    var owner_pid: Int? = nil
    var owner_start: String? = nil
    var udid: String? = nil
    var dictionary: [String: Any] {
        (try? JSONSerialization.jsonObject(with: JSONEncoder().encode(self))) as? [String: Any] ?? [:]
    }
}
struct OptimizationCandidate: Decodable, Identifiable {
    let id: String
    let title: String
    let reason: String
    let effect: String
    let payload: ActionPayload
}

struct JobRecord: Decodable {
    let id: String
    let project: String
    let status: String
    let created: Double
    let display_command: String
    let cwd: String
    let child_pid: Int?
    let exit_code: Int?
    let log: String?
    var isActive: Bool { status == "queued" || status == "running" }
    var statusLabel: String {
        ["queued": "En espera", "running": "En ejecución", "passed": "Correcta",
         "failed": "Falló", "cancelled": "Cancelada", "abandoned": "Interrumpida",
         "timed_out": "Tiempo agotado", "deferred": "Pospuesta",
         "cleanup_failed": "Limpieza sin confirmar"][status] ?? status
    }
}

struct SimulatorRecord: Decodable {
    let name: String
    let udid: String
    let runtime: String
    let active_test: Bool
}

struct Snapshot: Decodable {
    let timestamp: Double
    let system: SystemState
    let jobs: [JobRecord]
    let claude: [ProcessRecord]
    let browsers: [ProcessRecord]
    let tests: [ProcessRecord]
    let simulators: [SimulatorRecord]
    let diagnostics: [ProcessRecord]?
    let processes: [ProcessRecord]
    let agents: [ProcessRecord]?
    let optimization: [OptimizationCandidate]?
    var process_coverage: ProcessCoverage? = nil
    var projects: [ProjectRecord]? = nil
    var origin_coverage: OriginCoverage? = nil
    var alerts: [AlertRecord]? = nil
    var alert_settings: AlertSettings? = nil
    var alert_preferences_warning: String? = nil
    var docker: DockerInventory? = nil
    var capacity: CapacityRecord? = nil

    func count(_ section: Section) -> Int {
        switch section {
        case .storage: return 0
        case .overview: return processes.count
        case .projects: return projects?.count ?? 0
        case .alerts: return alerts?.count ?? 0
        case .docker: return docker?.containers?.count ?? 0
        case .agents: return agents?.count ?? claude.count
        case .hardware: return system.cores
        case .tests: return jobs.filter(\.isActive).count + tests.count
        case .claude: return claude.count
        case .browsers: return browsers.count
        case .simulators: return simulators.count
        case .diagnostics: return diagnostics?.count ?? 0
        case .processes: return processes.count
        }
    }

    func rows(for section: Section) -> [ResourceRow] {
        switch section {
        case .tests:
            return jobs.filter(\.isActive).map(ResourceRow.init(job:)) + tests.map { ResourceRow(process: $0, section: .tests) }
        case .simulators: return simulators.map(ResourceRow.init(simulator:))
        default:
            let records: [ProcessRecord]
            switch section {
            case .claude: records = claude
            case .agents: records = agents ?? claude
            case .hardware, .storage: records = []
            case .browsers: records = browsers
            case .diagnostics: records = diagnostics ?? []
            default: records = processes
            }
            return records.map { ResourceRow(process: $0, section: section) }
        }
    }
}

struct ResourceRow: Identifiable, Hashable {
    let id: String
    let section: Section
    let title: String
    let subtitle: String
    let pid: Int
    let cpu: Double
    let memory: Int64
    let age: String
    let status: String
    let command: String
    let cwd: String
    let start: String
    let sessionID: String
    let deviceID: String
    let activeTest: Bool
    let jobID: String
    let logPath: String
    let process: ProcessRecord?
    var hasProcessMetrics: Bool { !start.isEmpty }
    var hasPID: Bool { hasProcessMetrics || pid > 0 }

    init(process p: ProcessRecord, section: Section) {
        id = "\(section.rawValue)-\(p.pid)-\(p.start ?? "")"
        self.section = section
        process = p
        title = p.name ?? p.provider ?? p.source ?? p.session ?? "Proceso"
        subtitle = section == .claude || section == .agents ? [p.provider ?? "Claude", p.tty ?? ""].joined(separator: " · ") : section == .diagnostics ? "diagnosticd" : (p.session ?? p.name ?? "")
        pid = p.pid; cpu = p.tree_cpu ?? p.cpu; memory = p.tree_rss_bytes ?? p.rss_bytes
        age = p.age; command = p.command ?? ""; cwd = p.origin?.canonical_path ?? p.cwd ?? ""; start = p.start ?? ""
        status = p.activity.map { $0.contains("descendientes domina") ? "Hijos activos" : $0.hasPrefix("CPU observada") ? "CPU activa" : $0.hasPrefix("Sin CPU significativa") ? "CPU baja" : "Sin intervalo" } ?? (section == .tests ? "Externa" : section == .diagnostics ? (p.device_udid == nil ? "Sistema" : "Simulador") : "Abierta")
        sessionID = p.session_id ?? ""; deviceID = p.device_udid ?? ""; activeTest = p.active_test ?? false
        jobID = ""; logPath = ""
    }

    init(job j: JobRecord) {
        process = nil
        id = j.id; section = .tests; title = j.project; subtitle = j.id
        pid = j.child_pid ?? 0; cpu = 0; memory = 0
        age = Format.duration(Date().timeIntervalSince1970 - j.created)
        status = j.statusLabel; command = j.display_command; cwd = j.cwd; start = ""
        sessionID = ""; deviceID = ""; activeTest = false; jobID = j.isActive ? j.id : ""; logPath = j.log ?? ""
    }

    init(simulator d: SimulatorRecord) {
        process = nil
        id = d.udid; section = .simulators; title = d.name; subtitle = d.runtime
        pid = 0; cpu = 0; memory = 0; age = "—"
        status = d.active_test ? "Maestro activo" : "Encendido"
        command = ""; cwd = ""; start = ""; sessionID = ""
        deviceID = d.udid; activeTest = d.active_test; jobID = ""; logPath = ""
    }

    var actionTitle: String? {
        if !jobID.isEmpty || (section == .tests && !start.isEmpty) { return "Cancelar prueba" }
        if section == .browsers { return "Cerrar sesión" }
        if process?.provider != nil, process?.can_stop != false { return "Cerrar agente…" }
        if !deviceID.isEmpty && !activeTest { return "Apagar simulador" }
        return nil
    }

    var actionPayload: [String: Any]? {
        if !jobID.isEmpty { return ["kind": "job", "id": jobID] }
        if process?.provider != nil, process?.can_stop != false, pid > 1, !start.isEmpty { return ["kind": "agent", "pid": pid, "start": start] }
        if section == .tests || section == .browsers {
            guard pid > 0, !start.isEmpty else { return nil }
            return ["kind": section == .tests ? "test" : "browser", "pid": pid, "start": start]
        }
        if !deviceID.isEmpty && !activeTest { return ["kind": "simulator", "udid": deviceID] }
        return nil
    }

    func matches(_ query: String) -> Bool {
        query.isEmpty || [title, subtitle, String(pid), command, cwd, sessionID, process?.project ?? "", process?.origin?.canonical_path ?? ""].joined(separator: " ").localizedStandardContains(query)
    }
}

struct CPUSample: Identifiable {
    let date: Date
    let value: Double
    var segment: Int = 0
    var id: Date { date }
}

enum Format {
    static func number(_ value: Double, decimals: Int = 1) -> String {
        let f = NumberFormatter(); f.locale = Locale(identifier: "es_MX")
        f.maximumFractionDigits = decimals; f.minimumFractionDigits = 0
        return f.string(from: NSNumber(value: value)) ?? "—"
    }
    static func percent(_ value: Double) -> String { number(value) + "%" }
    static func memory(_ bytes: Int64) -> String { number(Double(bytes) / 1_073_741_824) + " GB" }
    static func residentMemory(_ bytes: Int64) -> String {
        if bytes >= 1_073_741_824 { return memory(bytes) }
        return number(Double(bytes) / 1_048_576) + " MB"
    }
    static func duration(_ seconds: Double) -> String {
        let n = max(0, Int(seconds))
        if n < 60 { return "\(n) s" }
        if n < 3600 { return "\(n / 60) min" }
        return "\(n / 3600) h \((n % 3600) / 60) min"
    }
}

struct MemoryPressure: Decodable {
    var status: String? = nil
    var source: String? = nil
    var measured_at: Double? = nil
    var reason: String? = nil
    var raw_value: Int? = nil
    var level: String? = nil
}
struct MemoryMetric: Decodable {
    var status: String? = nil
    var source: String? = nil
    var measured_at: Double? = nil
    var reason: String? = nil
    var total_bytes: Int64? = nil
    var app_bytes: Int64? = nil
    var wired_bytes: Int64? = nil
    var compressed_bytes: Int64? = nil
    var cache_bytes: Int64? = nil
    var used_bytes: Int64? = nil
    var occupied_including_cache_bytes: Int64? = nil
    var swap_bytes: Int64? = nil
}
struct CPUBreakdown: Decodable {
    var status: String? = nil
    var source: String? = nil
    var measured_at: Double? = nil
    var reason: String? = nil
    var user_percent: Double? = nil
    var system_percent: Double? = nil
    var idle_percent: Double? = nil
    var interval_start: Double? = nil
    var interval_end: Double? = nil
    var duration_seconds: Double? = nil
}
struct ProcessCoverage: Decodable {
    var inventory_count: Int? = nil
    var returned_count: Int? = nil
    var measured_count: Int? = nil
    var fallback_count: Int? = nil
    var unavailable_count: Int? = nil
    var own_cpu_sum: Double? = nil
    var capacity_percent: Double? = nil
    var cores: Int? = nil
    var inventory_started_at: Double? = nil
    var inventory_finished_at: Double? = nil
    var source: String? = nil
    var interval_start: Double? = nil
    var interval_end: Double? = nil
    var intervals_match_host: Bool? = nil
    var limitations: [String]? = nil
    var families: [ProcessFamilyCoverage]? = nil
}
struct ProcessFamilyCoverage: Decodable {
    let id: String
    var process_count: Int? = nil
    var measured_count: Int? = nil
    var own_cpu_sum: Double? = nil
    var capacity_percent: Double? = nil
}
