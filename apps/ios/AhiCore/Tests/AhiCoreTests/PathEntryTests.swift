import XCTest
@testable import AhiCore

// Twin of Android `PathEntryTest.kt`.
final class PathEntryTests: XCTestCase {
    private let garmin = "com.garmin.connect.mobile"

    func testAnOlderConnectionWithOneKnownOriginNeedsNoQuestion() {
        XCTAssertEqual(PathEntry.inferred(connected: true, origins: [garmin]), .garmin)
        XCTAssertEqual(PathEntry.inferred(connected: true, origins: ["com.example.app", garmin, garmin]), .garmin)
        XCTAssertEqual(PathEntry.inferred(connected: true, origins: ["com.strava.stravaride"]), .strava)
        // On iPhone the Fitbit app is its own choice: a Pixel Watch does not pair with it.
        XCTAssertEqual(PathEntry.inferred(connected: true, origins: ["com.fitbit.FitbitMobile"]), .fitbit)
        XCTAssertEqual(PathEntry.inferred(connected: true, origins: ["com.apple.health.A", "com.apple.health.B"]), .apple)
    }

    func testOtherwiseItAsks() {
        XCTAssertNil(PathEntry.inferred(connected: true, origins: []))
        XCTAssertNil(PathEntry.inferred(connected: true, origins: ["com.example.app"]))
        XCTAssertNil(PathEntry.inferred(connected: true, origins: [garmin, "com.strava.stravaride"]))
        XCTAssertNil(PathEntry.inferred(connected: false, origins: [garmin]))
    }
}
