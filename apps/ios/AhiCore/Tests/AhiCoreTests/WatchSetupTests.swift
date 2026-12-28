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

    func testWorkoutsOfTheWatchAppInHealthProveBothPermissions() {
        let read = TestRead(workouts: 3, apps: ["com.garmin.connect.mobile", "com.apple.health.1234"])
        XCTAssertEqual(WatchSetup.verdict(brand: .garmin, origins: [], read: read), .seen(["com.garmin.connect.mobile"]))
        XCTAssertEqual(WatchSetup.verdict(brand: .apple, origins: [], read: read), .seen(["com.apple.health.1234"]))
        XCTAssertTrue(WatchSetup.done(.seen(["com.garmin.connect.mobile"])))
    }

    func testWorkoutsOfOtherAppsOnlySayTheWatchAppIsNotSaving() {
        let read = TestRead(workouts: 2, apps: ["com.apple.health.1234"])
        XCTAssertEqual(WatchSetup.verdict(brand: .garmin, origins: [], read: read), .otherApps(["com.apple.health.1234"]))
        XCTAssertFalse(WatchSetup.done(.otherApps(["com.apple.health.1234"])))
    }

    func testAnUnknownAppCountsForTheWatch() {
        let read = TestRead(workouts: 1, apps: ["com.example.newname"])
        XCTAssertEqual(WatchSetup.verdict(brand: .garmin, origins: [], read: read), .seen(["com.example.newname"]))
        XCTAssertEqual(WatchSetup.verdict(brand: .other, origins: [], read: TestRead(workouts: 1, apps: ["com.apple.health.1"])), .seen(["com.apple.health.1"]))
        XCTAssertEqual(WatchSetup.verdict(brand: nil, origins: [], read: TestRead(workouts: 1, apps: ["com.apple.health.1"])), .seen(["com.apple.health.1"]))
    }

    func testAnUploadedWorkoutWinsAndNothingReadIsNothing() {
        XCTAssertEqual(WatchSetup.verdict(brand: .garmin, origins: ["com.garmin.connect.mobile"], read: nil), .arrived(["com.garmin.connect.mobile"]))
        XCTAssertEqual(WatchSetup.verdict(brand: .garmin, origins: [], read: nil), .reading)
        XCTAssertEqual(WatchSetup.verdict(brand: .garmin, origins: [], read: TestRead()), .nothing)
        XCTAssertFalse(WatchSetup.done(.nothing))
        XCTAssertFalse(WatchSetup.done(.reading))
    }
}
