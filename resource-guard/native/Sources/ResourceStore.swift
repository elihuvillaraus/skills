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
    var errorDescription: String? { if case let .message(s) = self { return s }; return nil }
}

@MainActor
final class ResourceStore: ObservableObject {
    @Published var snapshot: Snapshot?
    @Published var section: Section = .overview
    @Published var search = ""
    @Published var selectedID: String?
    @Published var paused = false { didSet { if paused != oldValue { historyInterrupted = true } } }
    @Published var refreshing = false
    @Published var showInspector = true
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
    @Published var menuVisible = false
    @Published var appActive = true
    @Published var showOptimization = false
    @Published var detail: ProcessRecord?
    @Published var detailLoading = false
    @Published var detailTimestamp: Date?
    @Published var detailError: String?
    @Published var optimizationResults: [String] = []
    #if DEBUG
    @Published var captureScheme: ColorScheme?
    @Published var captureMonochrome = false
    #endif
    private var panel: PanelInfo?
    private var started = false
    private var detailGeneration = 0
    private let session: URLSession
    private let panelPath = FileManager.default.homeDirectoryForCurrentUser.appendingPathComponent("Library/Application Support/resource-guard/panel.json")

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

    var observationPresentation: ResourcePresentation {
        retainedWhenHidden(ResourceSemantics.workload(value: snapshot?.system.cpu_percent, observedAt: snapshot.map { Date(timeIntervalSince1970: $0.system.cpu_breakdown?.measured_at ?? $0.timestamp) }, now: now, paused: paused, refreshFailed: error != nil))
    }

    private func retainedWhenHidden(_ state: ResourcePresentation) -> ResourcePresentation {
        guard !appActive, !menuVisible, state.freshness == .live else { return state }
        return ResourcePresentation(severity: state.severity, freshness: .stale, label: state.label + " · histórica", symbol: state.symbol, reason: state.reason + " Lectura retenida mientras la app está inactiva.", observedAt: state.observedAt)
    }

    func visibilityChanged(active: Bool? = nil, menu: Bool? = nil) async {
        if let active { appActive = active }
        if let menu { menuVisible = menu }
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
        (snapshot?.rows(for: section) ?? []).filter { $0.matches(search) }
    }
    var selected: ResourceRow? { rows.first { $0.id == selectedID } }
    var activeTests: Int { (snapshot?.jobs.filter { $0.status == "running" }.count ?? 0) + (snapshot?.tests.count ?? 0) }

    func start() async {
        guard !started else { return }
        started = true
        appActive = NSApp.isActive
        pollingTask = Task { [weak self] in
            while !Task.isCancelled {
                do { try await Task.sleep(nanoseconds: 8_000_000_000) } catch { break }
                guard let self else { break }
                self.now = Date()
                await self.refresh()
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

    private func request(path: String, payload: [String: Any]? = nil) throws -> URLRequest {
        guard let panel, let full = URLComponents(string: panel.url), let host = full.host,
              host == "127.0.0.1", full.scheme == "http", let port = full.port,
              let token = full.fragment, !token.isEmpty,
              let url = URL(string: "http://127.0.0.1:\(port)\(path)") else {
            throw EngineError.message("La conexión local no es válida. Vuelve a actualizar para reconectar.")
        }
        var request = URLRequest(url: url)
        request.setValue(token, forHTTPHeaderField: "X-Recursos-Token")
        if let payload {
            request.httpMethod = "POST"
            request.setValue("application/json", forHTTPHeaderField: "Content-Type")
            request.httpBody = try JSONSerialization.data(withJSONObject: payload)
        }
        return request
    }

    private func checkedData(_ request: URLRequest) async throws -> Data {
        let (data, response) = try await session.data(for: request)
        guard let http = response as? HTTPURLResponse, (200..<300).contains(http.statusCode) else {
            let body = try? JSONSerialization.jsonObject(with: data) as? [String: String]
            throw EngineError.message(body?["error"] ?? "El motor no respondió. Actualiza para reconectar.")
        }
        return data
    }

    func refresh(force: Bool = false) async {
        guard !refreshing, force || (!paused && (NSApp.isActive || menuVisible)) else { return }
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
                ResourceHistory.append(value: next.system.cpu_percent, timestamp: next.system.cpu_breakdown?.measured_at ?? next.timestamp, to: &history, breakBefore: historyInterrupted)
                ResourceHistory.append(value: next.system.gpu?.percent, timestamp: next.timestamp, to: &gpuHistory, breakBefore: historyInterrupted || gpuInterrupted)
                let pressure = next.system.memory_pressure
                let level: Double? = pressure?.status == "ok" ? ["normal": 1.0, "warning": 2.0, "critical": 3.0][pressure?.level ?? ""] : nil
                ResourceHistory.append(value: level, timestamp: pressure?.measured_at ?? next.timestamp, to: &memoryHistory, breakBefore: historyInterrupted || memoryInterrupted)
                historyInterrupted = next.system.cpu_percent == nil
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
            historyInterrupted = true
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
