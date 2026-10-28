import XCTest
@testable import Recursos
final class DockerNativeTests: XCTestCase {
    func planData(operation: String = "stop", expires: Double = Date().timeIntervalSince1970 + 60) throws -> Data {
        try JSONSerialization.data(withJSONObject: ["plan_id":"p", "nonce":"n", "operation":operation, "confirmation":"CONFIRM", "created_at":1, "expires_at":expires, "effect":"Reviewed effect", "requires_irreversible_acknowledgement": operation == "project_down", "targets":[["kind":"container", "id":String(repeating:"a", count:64), "name":"service", "steps":[["action":operation == "project_down" ? "remove_container" : operation, "outcome":"pending"]]]], "retained_volumes":[], "retained_images":[], "retained_networks":[], "coverage":["complete":true,"reasons":[]], "warnings":[]])
    }
    func testLegacySnapshotAndNullableMeasurements() throws {
        let value = try JSONDecoder().decode(DockerInventory.self, from: Data(#"{"status":"ok","containers":[{"id":"old","name":"legacy"}]}"#.utf8))
        XCTAssertEqual(value.containers?.first?.name, "legacy")
        XCTAssertNil(value.containers?.first?.writable_bytes)
        XCTAssertNil(value.containers?.first?.uptime_seconds)
    }
    func testExactPendingStepsAndStartDecode() throws {
        let plan = try JSONDecoder().decode(DockerPlan.self, from: planData(operation:"start"))
        XCTAssertEqual(plan.operation, .start)
        XCTAssertEqual(plan.targets.first?.steps.first?.action, .start)
        XCTAssertEqual(plan.targets.first?.steps.first?.outcome, .pending)
        XCTAssertFalse(plan.isExpired())
        XCTAssertThrowsError(try JSONDecoder().decode(DockerStep.self, from: Data(#"{"action":"prune","outcome":"pending"}"#.utf8)))
    }
    @MainActor func testFailClosedExpiryAcknowledgmentAndStrictExecutePayload() async throws {
        var payloads: [[String:Any]] = []
        var responseOperation = "project_down"
        let store = DockerStore { _, payload in
            if let payload { payloads.append(payload) }
            return try JSONSerialization.data(withJSONObject:["operation_id":"op","plan_id":"p","operation":responseOperation,"state":"unknown","active":false,"targets":[],"warnings":[],"reinspection_required":true])
        }
        XCTAssertNil(store.selectedID)
        store.plan = try JSONDecoder().decode(DockerPlan.self, from: planData(expires:0))
        await store.execute(confirmation:"CONFIRM")
        XCTAssertTrue(payloads.isEmpty)
        store.plan = try JSONDecoder().decode(DockerPlan.self, from: planData(operation:"project_down"))
        await store.execute(confirmation:"CONFIRM")
        XCTAssertTrue(payloads.isEmpty)
        await store.execute(confirmation:"CONFIRM", irreversibleAcknowledged:true)
        XCTAssertEqual(payloads.last?["irreversible_acknowledged"] as? Bool, true)
        XCTAssertEqual(store.operation?.state, .unknown)
        responseOperation = "stop"
        store.plan = try JSONDecoder().decode(DockerPlan.self, from: planData())
        await store.execute(confirmation:"CONFIRM", irreversibleAcknowledged:true)
        XCTAssertEqual(Set(payloads.last!.keys), Set(["plan_id","nonce","confirmation"]))
        XCTAssertEqual(store.operation?.operation_id, "op")
        store.selectedID = nil
        XCTAssertNotNil(store.operation)
    }
    @MainActor func testDiskMeasurementRequiresExplicitPostAndNeverSelects() async throws {
        var paths: [String] = []
        let store = DockerStore { path, payload in
            paths.append(path + (payload == nil ? ":GET" : ":POST"))
            return Data(#"{"status":"idle","active":false,"containers":[],"volumes":[],"images":[],"coverage":{"complete":false,"reasons":["not measured"]}}"#.utf8)
        }
        await store.refreshDisk()
        XCTAssertEqual(paths, ["/api/docker/disk:GET"])
        await store.measureDisk()
        XCTAssertEqual(paths.last, "/api/docker/disk:POST")
        XCTAssertNil(store.selectedID)
    }
}

extension DockerNativeTests {
    func testAllRuntimeOutcomesRemainDistinctAndActivityCoverageIsEvidence() throws {
        for outcome in ["pending","succeeded","already_absent","already_stopped","blocked","failed","unknown"] {
            let data = try JSONSerialization.data(withJSONObject:["action":"remove_container","outcome":outcome,"error_code":"identity_changed"])
            let step = try JSONDecoder().decode(DockerStep.self,from:data)
            XCTAssertEqual(step.outcome.rawValue,outcome)
            XCTAssertEqual(step.error_code,"identity_changed")
        }
        let activity = try JSONDecoder().decode(DockerActivity.self,from:Data(#"{"classification":"insufficient","observed_seconds":null,"sample_count":1,"coverage":"partial","reasons":["unknown I/O"],"samples":[{"cpu_percent":0,"network_rx_bytes":null}]}"#.utf8))
        XCTAssertEqual(activity.classification,.insufficient)
        XCTAssertNil(activity.observed_seconds)
        XCTAssertNil(activity.samples?.first?.network_rx_bytes)
        XCTAssertEqual(activity.samples?.first?.cpu_percent,0)
        XCTAssertThrowsError(try JSONDecoder().decode(DockerActivity.self,from:Data(#"{"classification":"abandoned"}"#.utf8)))
    }
    func testEligibilityIsClosedAndNeverUsesAgeOrCPU() throws {
        for (state, start, stop, restart) in [("created",true,false,true),("exited",true,false,true),("running",false,true,true),("paused",false,false,false),("restarting",false,false,false),("removing",false,false,false),("unknown",false,false,false)] {
            let row = try JSONDecoder().decode(ContainerRecord.self,from:JSONSerialization.data(withJSONObject:["id":String(repeating:"a",count:64),"state":state,"cpu_percent":0,"created_at":"2000-01-01T00:00:00Z"]))
            XCTAssertEqual(row.canStart,start)
            XCTAssertEqual(row.canStop,stop)
            XCTAssertEqual(row.canRestart,restart)
        }
    }
    @MainActor func testTimeoutRecoveryReusesExactTokensAndBlocksNewReview() async throws {
        var sent: [[String:Any]] = []
        let store = DockerStore { path,payload in
            XCTAssertEqual(path,"/api/docker/execute")
            sent.append(payload!)
            if sent.count == 1 { throw EngineError.message("timeout") }
            return Data(#"{"operation_id":"same","plan_id":"p","operation":"restart","state":"unknown","active":false,"targets":[],"warnings":["intent persisted"],"reinspection_required":true}"#.utf8)
        }
        store.plan = try JSONDecoder().decode(DockerPlan.self,from:planData(operation:"restart"))
        await store.execute(confirmation:"CONFIRM")
        XCTAssertTrue(store.recoveryPending)
        XCTAssertNil(store.plan)
        await store.recoverExecution()
        XCTAssertEqual(sent.count,2)
        XCTAssertEqual(sent[0]["nonce"] as? String,sent[1]["nonce"] as? String)
        XCTAssertEqual(sent[0]["plan_id"] as? String,sent[1]["plan_id"] as? String)
        XCTAssertFalse(store.recoveryPending)
        XCTAssertEqual(store.operation?.state,.unknown)
    }
}
extension DockerNativeTests {
    func testFreshDetailCannotEraseStatsOrAttachThemAcrossRestart() throws {
        func row(_ start: String,_ cpu: Double?) throws -> ContainerRecord {
            var value: [String:Any] = ["id":"same","state":"running","started_at":start]
            if let cpu { value["cpu_percent"] = cpu; value["stats_measured_at"] = 100 }
            return try JSONDecoder().decode(ContainerRecord.self,from:JSONSerialization.data(withJSONObject:value))
        }
        let inventory = try row("first",42)
        XCTAssertEqual(try row("first",nil).retainingCurrentStats(from:inventory,detailMeasuredAt:200,inventoryMeasuredAt:100).cpu_percent,42)
        XCTAssertNil(try row("restarted",nil).retainingCurrentStats(from:inventory,detailMeasuredAt:200,inventoryMeasuredAt:100).cpu_percent)
    }
}
extension DockerNativeTests {
    @MainActor func testLateDetailDoesNotReplaceNewSelection() async throws {
        let firstID = String(repeating:"a",count:64), secondID = String(repeating:"b",count:64)
        var firstStarted = false
        let store = DockerStore { path,_ in
            let first = path.hasSuffix(firstID)
            if first { firstStarted = true; try await Task.sleep(for:.milliseconds(20)) }
            return try JSONSerialization.data(withJSONObject:["status":"ready","container":["id":first ? firstID : secondID],"coverage":["complete":true,"reasons":[]]])
        }
        let slow = Task { await store.select(firstID) }
        while !firstStarted { await Task.yield() }
        await store.select(secondID)
        await slow.value
        XCTAssertEqual(store.selectedID,secondID)
        XCTAssertEqual(store.detail?.container?.id,secondID)
        XCTAssertFalse(store.loadingDetail)
    }
    @MainActor func testConcurrentExecuteClicksSubmitOnce() async throws {
        var requests = 0
        let store = DockerStore { _,_ in
            requests += 1
            try await Task.sleep(for:.milliseconds(20))
            return Data(#"{"operation_id":"op","plan_id":"p","operation":"stop","state":"completed","active":false,"targets":[],"warnings":[],"reinspection_required":false}"#.utf8)
        }
        store.plan = try JSONDecoder().decode(DockerPlan.self,from:planData())
        let first = Task { await store.execute(confirmation:"CONFIRM") }
        while requests == 0 { await Task.yield() }
        await store.execute(confirmation:"CONFIRM")
        await first.value
        XCTAssertEqual(requests,1)
        XCTAssertEqual(store.operation?.state,.completed)
    }
}
extension DockerNativeTests {
    @MainActor func testInitialProvenRefusalUnlocksReviewAndRetainsPriorResult() async throws {
        for status in [409,503] {
            var attempts = 0
            let store = DockerStore { _,_ in
                attempts += 1
                throw EngineError.response(status:status,message:"not accepted",accepted:false)
            }
            store.operation = try JSONDecoder().decode(DockerOperation.self,from:Data(#"{"operation_id":"prior","plan_id":"prior-plan","operation":"stop","state":"partial","active":false,"targets":[],"warnings":["retained"],"reinspection_required":true}"#.utf8))
            store.plan = try JSONDecoder().decode(DockerPlan.self,from:planData())
            await store.execute(confirmation:"CONFIRM")
            XCTAssertFalse(store.recoveryPending)
            XCTAssertNil(store.plan)
            XCTAssertTrue(store.error?.contains("revisión") == true)
            XCTAssertEqual(store.operation?.state,.partial)
            store.plan = try JSONDecoder().decode(DockerPlan.self,from:planData())
            await store.execute(confirmation:"CONFIRM")
            XCTAssertEqual(attempts,2)
        }
    }
    @MainActor func testProvenRefusalDuringRecoveryCannotEraseEarlierAmbiguity() async throws {
        var attempts = 0
        let store = DockerStore { _,_ in
            attempts += 1
            if attempts == 1 { throw EngineError.message("timeout") }
            throw EngineError.response(status:409,message:"expired",accepted:false)
        }
        store.plan = try JSONDecoder().decode(DockerPlan.self,from:planData())
        await store.execute(confirmation:"CONFIRM")
        await store.recoverExecution()
        XCTAssertTrue(store.recoveryPending)
        XCTAssertNil(store.plan)
        await store.recoverExecution()
        XCTAssertEqual(attempts,3)
        XCTAssertTrue(store.recoveryPending)
    }
    @MainActor func testUnprovenHTTPFailureRemainsAmbiguousAndUnknownResultVisible() async throws {
        for status in [401,500,503] {
            let store = DockerStore { _,_ in throw EngineError.response(status:status,message:"unproven",accepted:nil) }
            store.operation = try JSONDecoder().decode(DockerOperation.self,from:Data(#"{"operation_id":"prior","plan_id":"prior-plan","operation":"stop","state":"unknown","active":false,"targets":[],"warnings":[],"reinspection_required":true}"#.utf8))
            store.plan = try JSONDecoder().decode(DockerPlan.self,from:planData())
            await store.execute(confirmation:"CONFIRM")
            XCTAssertTrue(store.recoveryPending)
            XCTAssertEqual(store.operation?.state,.unknown)
        }
    }
}
extension DockerNativeTests {
    func testEnvelopeFreshnessChoosesExecutionWithoutCrossingStats() throws {
        func row(_ state: String,_ start: String,_ cpu: Double?) throws -> ContainerRecord {
            var value: [String:Any] = ["id":"same","state":state,"started_at":start]
            if let cpu { value["cpu_percent"] = cpu; value["memory_bytes"] = 2048 }
            return try JSONDecoder().decode(ContainerRecord.self,from:JSONSerialization.data(withJSONObject:value))
        }
        let inventory = try row("running","old",42)
        let stopped = try row("exited","old",nil)
        let freshStop = stopped.retainingCurrentStats(from:inventory,detailMeasuredAt:200,inventoryMeasuredAt:100)
        XCTAssertEqual(freshStop.state,"exited")
        XCTAssertNil(freshStop.cpu_percent)
        XCTAssertNil(freshStop.memory_bytes)
        let restarted = try row("running","new",nil)
        let freshRestart = restarted.retainingCurrentStats(from:inventory,detailMeasuredAt:200,inventoryMeasuredAt:100)
        XCTAssertEqual(freshRestart.started_at,"new")
        XCTAssertNil(freshRestart.cpu_percent)
        let newerInventory = inventory.retainingCurrentStats(from:restarted,detailMeasuredAt:100,inventoryMeasuredAt:200)
        XCTAssertEqual(newerInventory.started_at,"new")
        XCTAssertNil(newerInventory.cpu_percent)
        XCTAssertNil(newerInventory.memory_bytes)
    }
    @MainActor func testConcurrentSameIDDetailUsesLatestRequestGeneration() async throws {
        let id = String(repeating:"a",count:64)
        var requests = 0
        let store = DockerStore { _,_ in
            requests += 1
            let request = requests
            if request == 1 { try await Task.sleep(for:.milliseconds(20)) }
            return try JSONSerialization.data(withJSONObject:["status":"ready","measured_at":request,"container":["id":id,"name":request == 1 ? "old" : "new"],"coverage":["complete":true,"reasons":[]]])
        }
        let slow = Task { await store.select(id) }
        while requests == 0 { await Task.yield() }
        await store.select(id)
        await slow.value
        XCTAssertEqual(store.detail?.container?.name,"new")
        XCTAssertFalse(store.loadingDetail)
    }
    @MainActor func testTerminalOperationRefreshesSelectedStateAndPreservesUnknownResult() async throws {
        let id = String(repeating:"a",count:64)
        var paths: [String] = []
        let operationData = Data(#"{"operation_id":"op","plan_id":"p","operation":"stop","state":"unknown","active":false,"targets":[],"warnings":["unknown intent"],"reinspection_required":true}"#.utf8)
        let store = DockerStore { path,_ in
            paths.append(path)
            if path.hasPrefix("/api/docker/operation") { return operationData }
            return try JSONSerialization.data(withJSONObject:["status":"ready","measured_at":200,"container":["id":id,"state":"exited"],"coverage":["complete":true,"reasons":[]]])
        }
        store.selectedID = id
        store.operation = try JSONDecoder().decode(DockerOperation.self,from:operationData)
        await store.pollOperation()
        XCTAssertTrue(paths.contains("/api/docker/detail?id=" + id))
        XCTAssertEqual(store.detail?.container?.state,"exited")
        XCTAssertEqual(store.operation?.state,.unknown)
        XCTAssertTrue(store.operation?.reinspection_required == true)
    }
    @MainActor func testVerifiedRetirementClearsSelectionWithoutInventingSuccessForUnknownSteps() async throws {
        let id = String(repeating:"a",count:64)
        let data = try JSONSerialization.data(withJSONObject:["operation_id":"op","plan_id":"p","operation":"project_down","state":"partial","active":false,"targets":[["id":id,"kind":"container","steps":[["action":"remove_container","outcome":"succeeded"]]]],"warnings":[],"reinspection_required":true])
        let store = DockerStore { path,_ in
            XCTAssertTrue(path.hasPrefix("/api/docker/operation"))
            return data
        }
        store.selectedID = id
        store.operation = try JSONDecoder().decode(DockerOperation.self,from:data)
        await store.pollOperation()
        XCTAssertNil(store.selectedID)
        XCTAssertNil(store.detail)
        XCTAssertEqual(store.operation?.state,.partial)
    }
}
extension DockerNativeTests {
    func testSameExecutionUsesCurrentVisibleActivityInsteadOfRetainedDetail() throws {
        let detail = try JSONDecoder().decode(ContainerRecord.self,from:Data(#"{"id":"same","state":"running","started_at":"execution","activity":{"classification":"insufficient","sample_count":1,"observed_seconds":0,"coverage":{"complete":false,"reasons":["not continuous"]}}}"#.utf8))
        let inventory = try JSONDecoder().decode(ContainerRecord.self,from:Data(#"{"id":"same","state":"running","started_at":"execution","activity":{"classification":"active","sample_count":12,"observed_seconds":120,"coverage":{"complete":true,"reasons":[]}}}"#.utf8))
        let displayed = detail.retainingCurrentStats(from:inventory,detailMeasuredAt:100,inventoryMeasuredAt:200)
        XCTAssertEqual(displayed.activity?.classification,.active)
        XCTAssertEqual(displayed.activity?.sample_count,12)
        XCTAssertEqual(displayed.activity?.observed_seconds,120)
        if case .some(.detail(let coverage)) = displayed.activity?.coverage { XCTAssertTrue(coverage.complete) }
        else { XCTFail("Current observation coverage must remain visible") }
    }
}
