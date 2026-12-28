import XCTest
@testable import AhiCore

// Twin of Android `WatchSetupTest.kt`.
final class WatchSetupTests: XCTestCase {
    func testOnlyAWatchWithItsOwnAppShowsTheGuide() {
        XCTAssertEqual(WatchSetup.afterPicking(.apple), .permissions)
        for brand in WatchBrand.allCases where brand != .apple { XCTAssertEqual(WatchSetup.afterPicking(brand), .guide) }
    }

    func testAWatchOfTheOtherPhoneCannotConnect() {
        XCTAssertEqual(WatchBrand.allCases.filter { !$0.canConnect }, [.samsung])
    }

    func testStepsAreCountedToTheTest() {
        XCTAssertEqual(WatchSetup.permissionsPosition(.garmin), SetupPosition(2, 3))
        XCTAssertEqual(WatchSetup.testPosition(.garmin), SetupPosition(3, 3))
        XCTAssertEqual(WatchSetup.permissionsPosition(.apple), SetupPosition(1, 2))
        XCTAssertEqual(WatchSetup.testPosition(.apple), SetupPosition(2, 2))
    }

    func testOnlyAWorkoutThatArrivedProvesTheConnection() {
        XCTAssertFalse(WatchSetup.proven(origins: []))
        XCTAssertTrue(WatchSetup.proven(origins: ["com.garmin.connect.mobile"]))
    }
}
