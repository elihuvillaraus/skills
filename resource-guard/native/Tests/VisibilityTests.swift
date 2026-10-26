import XCTest
@testable import Recursos

final class VisibilityTests: XCTestCase {
    @MainActor
    func testVisibilityEventsRespectPauseWithoutConnectingToEngine() async {
        let store = ResourceStore()
        store.paused = true
        await store.visibilityChanged(active: true)
        await store.visibilityChanged(menu: true)
        XCTAssertNil(store.snapshot)
        XCTAssertFalse(store.refreshing)
        XCTAssertTrue(store.paused)
    }
}
