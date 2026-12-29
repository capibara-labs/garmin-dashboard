import XCTest
@testable import AhiCore

// Twin of Android `ConnectionCheckTest.kt`.
final class ConnectionCheckTests: XCTestCase {
    private let garmin = "com.garmin.connect.mobile"
    private let other = "com.apple.health.1234"
    private let day = Date(timeIntervalSince1970: 1_800_000_000)

    private func read(_ apps: [String]) -> TestRead {
        TestRead(workouts: apps.count, apps: apps, latest: Dictionary(uniqueKeysWithValues: apps.enumerated().map { ($1, day.addingTimeInterval(Double($0) * 60)) }))
    }

    func testEverythingWorksOnceAWorkoutArrived() {
        let c = ConnectionCheck(connected: true, brand: .garmin, read: read([garmin, other]), server: .ok, origins: [garmin])
        XCTAssertEqual(c.marks, [.connected: .ok, .watch: .ok, .server: .ok, .arrived: .ok])
        XCTAssertEqual(c.outcome, .works)
        XCTAssertEqual(c.lastApp, garmin)   // the newer workout of another app is not the watch's
        XCTAssertEqual(c.lastDate, day)
    }

    func testWithoutWorkoutsArrivedTheConnectionWorksButWaits() {
        let c = ConnectionCheck(connected: true, brand: nil, read: read([garmin]), server: .ok, origins: [])
        XCTAssertEqual(c.marks[.arrived], .waiting)
        XCTAssertEqual(c.outcome, .waiting)
    }

    func testNotConnectedOnlyAsksToConnect() {
        let c = ConnectionCheck(connected: false, brand: .garmin, read: nil, server: nil, origins: [])
        XCTAssertEqual(c.marks, [.connected: .missing, .watch: .blocked, .server: .blocked, .arrived: .blocked])
        XCTAssertEqual(c.outcome, .broken)
    }

    func testAPhoneWithoutTheWatchWorkoutsIsMissingEvenIfSomeArrivedBefore() {
        let none = ConnectionCheck(connected: true, brand: .garmin, read: TestRead(), server: .ok, origins: [garmin])
        XCTAssertEqual(none.marks[.watch], .missing)
        XCTAssertEqual(none.outcome, .broken)
        let others = ConnectionCheck(connected: true, brand: .garmin, read: read([other]), server: .ok, origins: [])
        XCTAssertEqual(others.verdict, .otherApps([other]))
        XCTAssertEqual(others.marks[.watch], .missing)
        XCTAssertNil(others.lastApp)
    }

    func testAWalkWithoutDistanceIsExplained() {
        var found = read([garmin])
        found.withoutDistance = [garmin]
        let c = ConnectionCheck(connected: true, brand: .garmin, read: found, server: .ok, origins: [])
        XCTAssertTrue(c.lastWithoutDistance)
        XCTAssertEqual(c.marks[.watch], .missing)
        XCTAssertEqual(c.outcome, .broken)
    }

    func testAnyServerProblemIsMissing() {
        for answer: ServerAnswer? in [.offline, .rejected, .down, nil] {
            let c = ConnectionCheck(connected: true, brand: .garmin, read: read([garmin]), server: answer, origins: [garmin])
            XCTAssertEqual(c.marks[.server], .missing)
            XCTAssertEqual(c.outcome, .broken)
        }
    }
}
