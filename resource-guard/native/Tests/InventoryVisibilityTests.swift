import XCTest
@testable import Recursos

final class InventoryVisibilityTests: XCTestCase {
    func testVisiblePanelUpdatesWhileAnotherAppHasFocus() {
        XCTAssertTrue(ResourceStore.inventoryRefreshAllowed(force: false, paused: false, active: false, menu: false, window: true))
        XCTAssertFalse(ResourceStore.inventoryRefreshAllowed(force: false, paused: false, active: false, menu: false, window: false))
    }
    func testPauseStillStopsVisiblePanelAndExplicitUpdateStillWorks() {
        XCTAssertFalse(ResourceStore.inventoryRefreshAllowed(force: false, paused: true, active: false, menu: false, window: true))
        XCTAssertTrue(ResourceStore.inventoryRefreshAllowed(force: true, paused: true, active: false, menu: false, window: true))
    }
}
