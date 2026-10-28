import AppKit
import Foundation
import SwiftUI

struct PanelInfo: Decodable {
    let pid: Int
    let start: String
    let url: String
}

enum EngineError: LocalizedError {
    case message(String)
    case response(status: Int, message: String, accepted: Bool?)
    var errorDescription: String? {
        switch self {
        case .message(let text), .response(_, let text, _): return text
        }
    }
}

@MainActor
final class ResourceStore: ObservableObject {
    lazy var docker = DockerStore { [weak self] path, payload in
        guard let self else { throw EngineError.message("Motor no disponible.") }
        self.panel = try self.loadPanelInfo()
        return try await self.checkedData(self.request(path: path, payload: payload))
    }
    lazy var storage = StorageStore { [weak self] path, payload in
        guard let self else { throw EngineError.message("Motor no disponible.") }
        self.panel = try self.loadPanelInfo()
        return try await self.checkedData(self.request(path: path, payload: payload))
    }
    @Published var snapshot: Snapshot?
    @Published var section: Section = .overview
    @Published var search = ""
    @Published var selectedID: String?
    @Published var selectedProjectID: String? { didSet { if oldValue != selectedProjectID { selectedMemberIdentity = nil; selectedID = nil } } }
    @Published var selectedAlertID: String?
    @Published var selectedMemberIdentity: ProcessIdentity?
    private var observationEpoch = ObservationEpoch()
    @Published var paused = false {
        didSet {
            guard paused != oldValue else { return }
            observationEpoch.update(observing: false)
            invalidateCPU(clear: !paused)
        }
    }
    @Published var refreshing = false
    @Published var showInspector = false
    @Published var message: String?
    @Published var error: String?
    @Published var actionRunning = false
    @Published var history: [CPUSample] = []
    @Published var gpuHistory: [CPUSample] = []
    @Published var memoryHistory: [CPUSample] = []
    @Published var now = Date()
    @Published var lastValidPressure: MemoryPressure?
    private var historyInterrupted = false
    private var gpuInterrupted = false
    private var memoryInterrupted = false
    private var pollingTask: Task<Void, Never>?
    @Published var liveCPU: LiveCPURecord?
    @Published var cpuError: String?
    @Published var cpuRefreshing = false
    private var cpuGeneration = 0
    private var cpuMinimumStart: Double = 0
    private var lastInventoryRequest = Date.distantPast
    @Published var menuVisible = false
    @Published var appActive = true
    @Published var showOptimization = false
    @Published var detail: ProcessRecord?
    @Published var detailLoading = false
    @Published var detailTimestamp: Date?
    @Published var detailError: String?
    @Published var optimizationResults: [String] = []
    #if DEBUG
    @Published var captureMonochrome = false
    @Published var captureColorScheme: ColorScheme?
    #endif
    private var panel: PanelInfo?
    private var started = false
    private var detailGeneration = 0
    private let session: URLSession
    private let panelPath: URL = {
        #if DEBUG
        let arguments = ProcessInfo.processInfo.arguments
        if let index = arguments.firstIndex(of: "--panel-info"), arguments.indices.contains(index + 1) {
            return URL(fileURLWithPath: arguments[index + 1])
        }
        #endif
        return FileManager.default.homeDirectoryForCurrentUser.appendingPathComponent("Library/Application Support/resource-guard/panel.json")
    }()

    init() {
        let config = URLSessionConfiguration.ephemeral
        config.timeoutIntervalForRequest = 20
        config.timeoutIntervalForResource = 25
        session = URLSession(configuration: config)
    }

    var memoryPresentation: ResourcePresentation {
        let pressure = snapshot?.system.memory_pressure
        let valid = pressure?.status == "ok" && ["normal", "warning", "critical"].contains(pressure?.level ?? "")
        let retained = valid ? pressure : lastValidPressure
        return retainedWhenHidden(ResourceSemantics.memory(pressure: retained, observedAt: retained?.measured_at.map { Date(timeIntervalSince1970: $0) }, now: now, paused: paused, refreshFailed: error != nil || !valid))
    }

    var currentCPU: Double? { liveCPU?.value(now: now, notBefore: cpuMinimumStart) }
    var currentGPU: Double? {
        guard let snapshot else { return nil }
        let value = snapshot.system.gpu?.percent
        let state = ResourceSemantics.workload(value: value, observedAt: Date(timeIntervalSince1970: snapshot.timestamp), now: now, paused: paused, refreshFailed: error != nil)
        return state.freshness == .live ? value : nil
    }
    var cpuBarLabel: String { liveCPU?.barLabel(now: now, paused: paused, notBefore: cpuMinimumStart) ?? (paused ? "CPU · pausa" : "CPU —") }
    var displaySystem: SystemState? {
        guard var system = snapshot?.system else { return nil }
        system.cpu_percent = currentCPU
        system.cpu_breakdown = currentCPU == nil ? nil : liveCPU?.cpu_breakdown
        return system
    }
    var observationPresentation: ResourcePresentation {
        ResourceSemantics.workload(value: currentCPU, observedAt: liveCPU?.cpu_breakdown.measured_at.map { Date(timeIntervalSince1970: $0) }, now: now, paused: paused, refreshFailed: cpuError != nil)
    }

    func invalidateCPU(clear: Bool = true) {
        observationEpoch.reset()
        cpuGeneration += 1
        historyInterrupted = true; gpuInterrupted = true; memoryInterrupted = true
        if clear { liveCPU = nil; cpuMinimumStart = Date().timeIntervalSince1970 }
        now = Date()
    }

    func refreshCPU(force: Bool = false) async {
        guard !cpuRefreshing, force || !paused else { return }
        cpuRefreshing = true
        let generation = cpuGeneration
        defer { cpuRefreshing = false }
        do {
            panel = try loadPanelInfo()
            var query = try request(path: "/api/cpu")
            query.timeoutInterval = 4
            let record = try JSONDecoder().decode(LiveCPURecord.self, from: await checkedData(query))
            guard generation == cpuGeneration else { return }
            now = Date()
            if let previous = liveCPU?.cpu_breakdown.measured_at, let next = record.cpu_breakdown.measured_at, next < previous { return }
            liveCPU = record; cpuError = nil
            ResourceHistory.append(value: record.value(now: now, notBefore: cpuMinimumStart), timestamp: record.cpu_breakdown.measured_at ?? now.timeIntervalSince1970, to: &history, breakBefore: historyInterrupted)
            historyInterrupted = record.value(now: now, notBefore: cpuMinimumStart) == nil
        } catch {
            guard generation == cpuGeneration else { return }
            cpuError = "No se pudo obtener una lectura actual de CPU."
            liveCPU = nil; historyInterrupted = true
        }
    }

    private var visibleInventoryWindow: Bool {
        NSApp?.windows.contains { $0.isVisible && !$0.isMiniaturized && $0.occlusionState.contains(.visible) && $0.frame.width >= 900 } ?? false
    }

    private func retainedWhenHidden(_ state: ResourcePresentation) -> ResourcePresentation {
        guard !appActive, !menuVisible, !visibleInventoryWindow, state.freshness == .live else { return state }
        return ResourcePresentation(severity: state.severity, freshness: .stale, label: state.label + " · histórica", symbol: state.symbol, reason: state.reason + " Lectura retenida mientras la app está inactiva.", observedAt: state.observedAt)
    }

    func visibilityChanged(active: Bool? = nil, menu: Bool? = nil) async {
        if let active { appActive = active }
        if let menu { menuVisible = menu }
        updateObservation()
        now = Date()
        if active == true || menu == true { await refresh() }
    }

    func rowPresentation(_ row: ResourceRow) -> ResourcePresentation {
        if !row.jobID.isEmpty, let job = snapshot?.jobs.first(where: { $0.id == row.jobID }) {
            return ResourceSemantics.job(status: job.status)
        }
        let sampleDate = row.process?.measured_at ?? snapshot?.timestamp
        let measured = row.process?.cpu_status.map { $0 == "measured" } ?? (row.process?.cpu_method == "intervalo libproc")
        let value = measured ? row.process?.cpu : nil
        return ResourceSemantics.workload(value: value, observedAt: sampleDate.map { Date(timeIntervalSince1970: $0) }, now: now, paused: paused, refreshFailed: error != nil)
    }

    var rows: [ResourceRow] {
        if section == .projects {
            let members = Set(snapshot?.projects?.first { $0.id == selectedProjectID }?.identities ?? [])
            return (snapshot?.processes ?? []).filter { members.contains(ProcessIdentity(pid: $0.pid, start: $0.start ?? "")) }.map { ResourceRow(process: $0, section: .processes) }.filter { $0.matches(search) }
        }
        return (snapshot?.rows(for: section) ?? []).filter { $0.matches(search) }
    }
    func updateObservation() { observationEpoch.update(observing: !paused && (menuVisible || visibleInventoryWindow)) }
    func saveAlertSettings(_ settings: AlertSettings) async { await alertPost(path: "/api/alerts/preferences", payload: ["settings": settings.dictionary]) }
    func suppressAlert(_ alert: AlertRecord, seconds: Int? = nil) async {
        var payload: [String: Any] = ["id": alert.id, "episode": alert.episode, "mode": seconds == nil ? "acknowledge" : "snooze"]
        if let seconds { payload["seconds"] = seconds }
        await alertPost(path: "/api/alerts/ack", payload: payload)
    }
    private func alertPost(path: String, payload: [String: Any]) async {
        do { _ = try await checkedData(request(path: path, payload: payload)); self.error = nil; await refresh(force: true); if self.error == nil { message = "Preferencias guardadas. La tabla muestra la siguiente lectura del motor." } }
        catch { self.error = error.localizedDescription }
    }
    func reviewAlert(_ alert: AlertRecord) {
        guard let identity = alert.identity, let process = snapshot?.processes.first(where: { $0.pid == identity.pid && $0.start == identity.start }) else { return }
        section = .processes
        selectedMemberIdentity = identity
        selectedID = ResourceRow(process: process, section: .processes).id
    }
    var selected: ResourceRow? { rows.first { $0.id == selectedID } }
    var activeTests: Int { (snapshot?.jobs.filter { $0.status == "running" }.count ?? 0) + (snapshot?.tests.count ?? 0) }

    func start() async {
        guard !started else { return }
        started = true
        appActive = NSApp.isActive
        pollingTask = Task { [weak self] in
            while !Task.isCancelled {
                do { try await Task.sleep(nanoseconds: 2_000_000_000) } catch { break }
                guard let self else { break }
                self.updateObservation()
                self.now = Date()
                Task { await self.refreshCPU() }
                if self.now.timeIntervalSince(self.lastInventoryRequest) >= 8 {
                    self.lastInventoryRequest = self.now
                    Task { await self.refresh() }
                }
            }
        }
        await refresh(force: true)
    }

    func loadPanelInfo() throws -> PanelInfo {
        try JSONDecoder().decode(PanelInfo.self, from: Data(contentsOf: panelPath))
    }

    func startEngine() async throws {
        let canonical = FileManager.default.homeDirectoryForCurrentUser.appendingPathComponent(".agents/skills/resource-guard/scripts/recursos.py")
        let bundled = Bundle.main.resourceURL?.appendingPathComponent("engine/scripts/recursos.py")
        let script = bundled.flatMap { FileManager.default.fileExists(atPath: $0.path) ? $0 : nil } ?? canonical
        guard FileManager.default.fileExists(atPath: script.path) else {
            throw EngineError.message("No se encuentra el motor local. Reinstala Recursos o la skill resource-guard.")
        }
        // Use the actual local Python interpreter, independent of Finder's PATH.
        let configured = Bundle.main.object(forInfoDictionaryKey: "ResourceGuardPython") as? String
        let python = configured.flatMap { FileManager.default.isExecutableFile(atPath: $0) ? $0 : nil } ?? "/usr/bin/python3"
        let result = try await Task.detached(priority: .utility) {
            let process = Process(); let output = Pipe()
            process.executableURL = URL(fileURLWithPath: python)
            process.arguments = [script.path, "panel", "--background"]
            process.standardOutput = output; process.standardError = output
            process.environment = ProcessInfo.processInfo.environment.merging(["PYTHONDONTWRITEBYTECODE": "1"]) { _, new in new }
            try process.run()
            let data = output.fileHandleForReading.readDataToEndOfFile()
            process.waitUntilExit()
            return (process.terminationStatus, String(data: data, encoding: .utf8) ?? "")
        }.value
        guard result.0 == 0 else { throw EngineError.message("No se pudo iniciar el motor: " + result.1) }
        panel = try loadPanelInfo()
    }

    func request(path: String, payload: [String: Any]? = nil) throws -> URLRequest {
        guard let panel, let full = URLComponents(string: panel.url), let host = full.host,
              host == "127.0.0.1", full.scheme == "http", let port = full.port,
              let token = full.fragment, !token.isEmpty,
              let url = URL(string: "http://127.0.0.1:\(port)\(path)") else {
            throw EngineError.message("La conexión local no es válida. Vuelve a actualizar para reconectar.")
        }
        var request = URLRequest(url: url)
        request.setValue(token, forHTTPHeaderField: "X-Recursos-Token")
        if path == "/api/state" { updateObservation(); if let epoch = observationEpoch.header { request.setValue(epoch, forHTTPHeaderField: "X-Recursos-Observation") } }
        if let payload {
            request.httpMethod = "POST"
            request.setValue("application/json", forHTTPHeaderField: "Content-Type")
            request.httpBody = try JSONSerialization.data(withJSONObject: payload)
        }
        return request
    }

    func checkedData(_ request: URLRequest) async throws -> Data {
        let (data, response) = try await session.data(for: request)
        guard let http = response as? HTTPURLResponse, (200..<300).contains(http.statusCode) else {
            let body = try? JSONSerialization.jsonObject(with: data) as? [String: Any]
            throw EngineError.response(status: (response as? HTTPURLResponse)?.statusCode ?? 0,
                                       message: body?["error"] as? String ?? "El motor no respondió. Actualiza para reconectar.",
                                       accepted: body?["accepted"] as? Bool)
        }
        return data
    }

    nonisolated static func inventoryRefreshAllowed(force: Bool, paused: Bool, active: Bool, menu: Bool, window: Bool) -> Bool {
        force || (!paused && (active || menu || window))
    }

    func refresh(force: Bool = false) async {
        let visibleWindow = !paused && visibleInventoryWindow
        guard !refreshing, Self.inventoryRefreshAllowed(force: force, paused: paused, active: !paused && NSApp.isActive, menu: menuVisible, window: visibleWindow) else { return }
        if force { Task { await self.refreshCPU(force: true) } }
        refreshing = true
        defer { refreshing = false }
        do {
            panel = try? loadPanelInfo()
            if panel == nil { try await startEngine() }
            let data: Data
            do { data = try await checkedData(request(path: "/api/state")) }
            catch {
                try await startEngine()
                data = try await checkedData(request(path: "/api/state"))
            }
            let next = try JSONDecoder().decode(Snapshot.self, from: data)
            now = Date()
            if snapshot?.timestamp != next.timestamp {
                ResourceHistory.append(value: next.system.gpu?.percent, timestamp: next.timestamp, to: &gpuHistory, breakBefore: historyInterrupted || gpuInterrupted)
                let pressure = next.system.memory_pressure
                let level: Double? = pressure?.status == "ok" ? ["normal": 1.0, "warning": 2.0, "critical": 3.0][pressure?.level ?? ""] : nil
                ResourceHistory.append(value: level, timestamp: pressure?.measured_at ?? next.timestamp, to: &memoryHistory, breakBefore: historyInterrupted || memoryInterrupted)
                gpuInterrupted = next.system.gpu?.percent == nil
                memoryInterrupted = level == nil
                if level != nil { lastValidPressure = pressure }
            }
            snapshot = next
            error = nil
            if selectedID != nil, selected == nil { selectedID = nil }
            if selected != nil { await loadDetail() }
        } catch {
            self.error = error.localizedDescription
            gpuInterrupted = true; memoryInterrupted = true
        }
    }

    func perform(_ row: ResourceRow) async {
        guard let payload = row.actionPayload, !actionRunning else { return }
        actionRunning = true
        defer { actionRunning = false }
        do {
            let data = try await checkedData(request(path: "/api/action", payload: payload))
            let body = try JSONDecoder().decode([String: String].self, from: data)
            message = body["message"] ?? "Acción completada."
            selectedID = nil
            await refresh(force: true)
        } catch { self.error = error.localizedDescription }
    }

    func loadDetail() async {
        detailGeneration += 1
        let generation = detailGeneration
        detail = nil; detailTimestamp = nil; detailError = nil; detailLoading = false
        guard let row = selected, row.process?.provider != nil || row.section == .overview || row.section == .processes else { return }
        guard row.pid > 1 else { detailError = "Proceso protegido del sistema. Su CPU figura en la lectura del equipo; no se detiene desde Recursos."; return }
        detailLoading = true
        defer { if generation == detailGeneration { detailLoading = false } }
        do {
            var query = URLComponents()
            query.queryItems = [URLQueryItem(name: "pid", value: String(row.pid)), URLQueryItem(name: "start", value: row.start)]
            let data = try await checkedData(request(path: "/api/detail?" + (query.percentEncodedQuery ?? "")))
            let record = try JSONDecoder().decode(ProcessRecord.self, from: data)
            if generation == detailGeneration { detail = record; detailTimestamp = record.measured_at.map { Date(timeIntervalSince1970: $0) } ?? Date() }
        } catch { if generation == detailGeneration { detailError = error.localizedDescription } }
    }

    func performPayload(_ payload: ActionPayload) async -> String {
        do {
            let data = try await checkedData(request(path: "/api/action", payload: payload.dictionary))
            return try JSONDecoder().decode([String: String].self, from: data)["message"] ?? "Solicitud enviada."
        } catch { return "Error: " + error.localizedDescription }
    }

    func applyOptimization(_ candidates: [OptimizationCandidate]) async {
        guard !actionRunning else { return }
        actionRunning = true; optimizationResults = []
        for candidate in candidates {
            let result = await performPayload(candidate.payload)
            optimizationResults.append(candidate.title + ": " + result)
        }
        actionRunning = false
        await refresh(force: true)
    }

    func openWebPanel() {
        if let info = try? loadPanelInfo(), let url = URL(string: info.url) { NSWorkspace.shared.open(url) }
    }
    func copy(_ string: String) { NSPasteboard.general.clearContents(); NSPasteboard.general.setString(string, forType: .string) }
    func reveal(_ path: String) { NSWorkspace.shared.activateFileViewerSelecting([URL(fileURLWithPath: path)]) }
}
