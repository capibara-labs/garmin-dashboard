import XCTest
@testable import AhiCore

// Twin of Android `WatchSetupTest.kt`.
final class WatchSetupTests: XCTestCase {
    func testOnlyAWatchWithItsOwnAppShowsTheGuide() {
        XCTAssertEqual(WatchSetup.afterPicking(.apple), .permissions)
        for brand in RunSource.allCases where brand != .apple { XCTAssertEqual(WatchSetup.afterPicking(brand), .guide) }
    }

    func testAWatchOfTheOtherPhoneCannotConnect() {
        XCTAssertEqual(RunSource.allCases.filter { !$0.canConnect }, [.samsung, .pixel])
    }

    func testStepsAreCountedToTheTest() {
        XCTAssertEqual(WatchSetup.permissionsPosition(.garmin), SetupPosition(2, 3))
        XCTAssertEqual(WatchSetup.testPosition(.garmin), SetupPosition(3, 3))
        XCTAssertEqual(WatchSetup.permissionsPosition(.apple), SetupPosition(1, 2))
        XCTAssertEqual(WatchSetup.testPosition(.apple), SetupPosition(2, 2))
    }

    func testOnlyAWorkoutThatArrivedProvesTheConnection() {
        XCTAssertEqual(WatchSetup.proven(source: .garmin, origins: []), [])
        XCTAssertEqual(WatchSetup.proven(source: .garmin, origins: ["com.strava.stravaride", "com.garmin.connect.mobile"]),
                       ["com.garmin.connect.mobile"])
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

    func testWhatArrivedFromAnotherAppDoesNotProveTheChosenOne() {
        let verdict = WatchSetup.verdict(brand: .garmin, origins: ["com.strava.stravaride"], read: TestRead())
        XCTAssertEqual(verdict, .nothing)
    }

    func testStravaAndAdidasOnlyCountTheirOwnPackage() {
        for source: RunSource in [.strava, .adidas] {
            XCTAssertFalse(source.counts("com.example.newname"))
            XCTAssertFalse(source.counts("com.apple.health.1234"))
        }
        XCTAssertTrue(RunSource.strava.counts("com.strava.stravaride"))
        XCTAssertTrue(RunSource.adidas.counts("com.runtastic.Runtastic"))
        XCTAssertFalse(RunSource.strava.counts("com.stravafake.app"))
        XCTAssertFalse(RunSource.other.counts("com.strava.stravaride"))
    }

    func testOneKnownSourceAmongWhatArrivedIsTheChoiceOfAnOlderConnection() {
        XCTAssertEqual(RunSource.inferred(origins: ["com.garmin.connect.mobile", "com.example.other"]), .garmin)
        XCTAssertEqual(RunSource.inferred(origins: ["com.apple.health.AAA", "com.apple.health.BBB"]), .apple)
        XCTAssertNil(RunSource.inferred(origins: ["com.garmin.connect.mobile", "com.apple.health.AAA"]))
        XCTAssertNil(RunSource.inferred(origins: ["com.example.other"]))
        XCTAssertNil(RunSource.inferred(origins: []))
    }

    /// The choice installed apps have stored is the raw value.
    func testStoredChoicesAreStillRead() {
        for name in ["apple", "garmin", "samsung", "fitbit", "huawei", "xiaomi", "amazfit", "polar", "coros", "suunto", "other"] {
            XCTAssertNotNil(RunSource(rawValue: name), name)
        }
    }
}
