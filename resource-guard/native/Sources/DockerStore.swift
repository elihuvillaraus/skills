import Foundation
import SwiftUI

@MainActor final class DockerStore: ObservableObject {
    typealias Transport = (String, [String: Any]?) async throws -> Data
    private let transport: Transport
    @Published var search = ""
    @Published var selectedID: String?
    @Published var detail: DockerDetail?
    @Published var disk: DockerDisk?
    @Published var plan: DockerPlan?
    @Published var operation: DockerOperation?
    @Published var loadingDetail = false
    @Published var planning = false
    @Published var executing = false
    @Published var measuring = false
    @Published var error: String?
    @Published private(set) var recoveryPending = false
    private var submittedPayload: [String: Any]?
    private var submittedAction: DockerAction?
    private var detailGeneration = 0
    private var refreshedOperationID: String?
    private var operationTask: Task<Void, Never>?
    private var diskTask: Task<Void, Never>?
    init(transport: @escaping Transport) { self.transport = transport }
    deinit { operationTask?.cancel(); diskTask?.cancel() }
    private func read<T: Decodable>(_ path: String, _ payload: [String:Any]? = nil) async throws -> T {
        try JSONDecoder().decode(T.self, from: await transport(path, payload))
    }
    static func validID(_ id: String) -> Bool { id.count == 64 && id.utf8.allSatisfy { (48...57).contains($0) || (97...102).contains($0) } }
    func select(_ id: String?) async {
        detailGeneration += 1
        let generation = detailGeneration
        selectedID = id; detail = nil
        guard let id, Self.validID(id) else { loadingDetail = false; return }
        loadingDetail = true
        do {
            let response: DockerDetail = try await read("/api/docker/detail?id=" + id)
            guard selectedID == id, generation == detailGeneration else { return }
            guard response.container == nil || response.container?.id == id else { throw EngineError.message("La identidad del detalle cambió. Actualiza el inventario.") }
            detail = response; error = nil
        } catch { if selectedID == id, generation == detailGeneration { self.error = error.localizedDescription } }
        if selectedID == id, generation == detailGeneration { loadingDetail = false }
    }
    func refreshDisk() async {
        do { disk = try await read("/api/docker/disk"); error = nil; if disk?.active == true && diskTask == nil { observeDisk() } } catch { self.error = error.localizedDescription }
    }
    func measureDisk() async {
        guard !measuring, disk?.active != true else { return }
        measuring = true
        defer { measuring = false }
        do { disk = try await read("/api/docker/disk", [:]); error = nil; observeDisk() }
        catch { self.error = error.localizedDescription }
    }
    private func observeDisk() {
        guard disk?.active == true else { return }
        diskTask?.cancel()
        diskTask = Task { [weak self] in
            while !Task.isCancelled {
                try? await Task.sleep(for: .seconds(1))
                guard !Task.isCancelled, let self else { return }
                await self.refreshDisk()
                if self.disk?.active != true { self.diskTask = nil; return }
            }
        }
    }
    func review(_ action: DockerAction, container: ContainerRecord) async {
        guard !planning, !executing, operation?.active != true, !recoveryPending, Self.validID(container.id) else { return }
        guard action == .project_down ? !(container.compose_project ?? "").isEmpty : action == .stop ? container.canStop : action == .start ? container.canStart : container.canRestart else { return }
        planning = true; plan = nil; error = nil
        defer { planning = false }
        let payload: [String:Any] = action == .project_down ? ["operation":action.rawValue,"project_name":container.compose_project!] : ["operation":action.rawValue,"container_id":container.id]
        do {
            let response: DockerPlan = try await read("/api/docker/plans", payload)
            guard response.operation == action else { throw EngineError.message("El plan recibido no corresponde a la acción solicitada.") }
            plan = response
        } catch { self.error = error.localizedDescription }
    }
    func execute(confirmation: String, irreversibleAcknowledged: Bool = false) async {
        guard !executing, operation?.active != true, !recoveryPending, let plan, !plan.isExpired(), plan.coverage.complete,
              !plan.targets.isEmpty, confirmation == plan.confirmation,
              (!plan.requires_irreversible_acknowledgement || irreversibleAcknowledged),
              (plan.operation != .project_down || irreversibleAcknowledged) else { return }
        var payload: [String:Any] = ["plan_id":plan.plan_id,"nonce":plan.nonce,"confirmation":confirmation]
        if plan.operation == .project_down { payload["irreversible_acknowledged"] = true }
        submittedPayload = payload; submittedAction = plan.operation
        await submit(payload)
    }
    private func submit(_ payload: [String:Any]) async {
        guard !executing else { return }
        let previouslyAmbiguous = recoveryPending
        executing = true; error = nil
        defer { executing = false }
        do {
            let response: DockerOperation = try await read("/api/docker/execute", payload)
            guard response.plan_id == payload["plan_id"] as? String, response.operation == submittedAction else {
                throw EngineError.message("La respuesta no corresponde al plan aceptado.")
            }
            operation = response
            recoveryPending = false; submittedPayload = nil; submittedAction = nil; plan = nil
            observeOperation()
            await refreshSelectedAfterTerminal(response)
        } catch {
            plan = nil
            if !previouslyAmbiguous, case EngineError.response(_, _, .some(false)) = error {
                recoveryPending = false; submittedPayload = nil; submittedAction = nil
                self.error = "El motor confirmó que no aceptó la acción. Prepara una nueva revisión antes de intentarlo otra vez. " + error.localizedDescription
            } else {
                recoveryPending = true
                self.error = "No se conoce el resultado de la solicitud. Recupera el mismo resultado antes de iniciar otra acción. " + error.localizedDescription
            }
        }
    }
    func recoverExecution() async { guard recoveryPending, let submittedPayload else { return }; await submit(submittedPayload) }
    func pollOperation() async {
        guard let id = operation?.operation_id, let encoded = id.addingPercentEncoding(withAllowedCharacters: .alphanumerics) else { return }
        do {
            let response: DockerOperation = try await read("/api/docker/operation?id=" + encoded)
            guard response.operation_id == id else { throw EngineError.message("La operación recibida tiene otra identidad.") }
            operation = response; error = nil
            await refreshSelectedAfterTerminal(response)
        } catch { self.error = error.localizedDescription }
    }
    private func refreshSelectedAfterTerminal(_ result: DockerOperation) async {
        guard !result.active, refreshedOperationID != result.operation_id else { return }
        refreshedOperationID = result.operation_id
        guard let id = selectedID else { return }
        let removed = result.targets.contains { target in
            target.kind == "container" && target.id == id && target.steps.contains {
                $0.action == .remove_container && ($0.outcome == .succeeded || $0.outcome == .already_absent)
            }
        }
        await select(removed ? nil : id)
    }
    private func observeOperation() {
        operationTask?.cancel()
        operationTask = Task { [weak self] in
            while !Task.isCancelled {
                guard let self, self.operation?.active == true else { return }
                try? await Task.sleep(for: .seconds(1))
                guard !Task.isCancelled else { return }
                await self.pollOperation()
            }
        }
    }
}
