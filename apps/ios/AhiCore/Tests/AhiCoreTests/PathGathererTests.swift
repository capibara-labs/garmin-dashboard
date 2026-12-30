import XCTest
import HealthKit
@testable import AhiCore

final class MemoryKeyValue: KeyValue {
    var values: [String: String] = [:]
    func string(_ key: String) -> String? { values[key] }
    func set(_ value: String?, for key: String) { values[key] = value }
}

private final class NoSleep: SleepGateway {
    func sleepSamples(from: Date, to: Date) async throws -> [RawSleep] { [] }
    func hrvSamples(from: Date, to: Date) async throws -> [HrvSample] { [] }
    func shouldAskSleep() async -> Bool { false }
}

// Twin of Android `PathGathererTest.kt`.
final class PathGathererTests: XCTestCase {
    private let now = Date(timeIntervalSince1970: 1_800_000_000)
    private var connectedAt: Date { now.addingTimeInterval(-86400) }
    private let strava = "com.strava.stravaride"
    private let garmin = "com.garmin.connect.mobile"

    private func ago(_ seconds: Double) -> Date { now.addingTimeInterval(-seconds) }

    private func session(_ origin: String, _ end: Date, _ type: HKWorkoutActivityType = .running) -> HkSession {
        HkSession(id: "\(origin)\(end)\(type.rawValue)", start: end.addingTimeInterval(-1800), end: end, startOffset: nil, endOffset: nil,
                  activityType: type, origin: origin)
    }

    private func read(_ sessions: [HkSession] = [], distance: [String] = []) async -> TestRead {
        let hk = FakeHk()
        hk.modified = sessions
        hk.distanceSources = distance
        return await TestRead.run(rows: [.workouts], hk: hk, sleep: NoSleep(), now: now)
    }

    private func state(_ read: TestRead?, llegada: Llegada? = nil, answered: Bool = true, runOrigins: [String] = []) -> PhoneState {
        var s = PhoneState(source: .strava, now: now)
        s.claimedAt = connectedAt
        s.asked = [.workouts]
        s.connected = true
        s.connectedAt = connectedAt
        s.read = read
        s.llegada = llegada
        s.serverAnswered = answered
        s.runOrigins = runOrigins
        s.lastSuccess = ago(60)
        return s
    }

    private func llegada(_ end: Date, counts: Bool = true) -> Llegada {
        Llegada(app: strava, km: 5, durationS: 1800, endedAt: end, counts: counts)
    }

    private func path(_ s: PhoneState) -> ConnectionPath { ConnectionPath.of(PathGatherer.facts(s)) }

    func testTheNewestRunIsOfTheChosenAppAndNotTheGymSessionAfterIt() async {
        let found = await read([session(strava, ago(600)), session(strava, ago(60), .yoga), session(garmin, ago(30))])
        let facts = PathGatherer.facts(state(found))
        XCTAssertEqual(facts.own, OwnRun(afterConnect: true, noDistance: false, minutes: 10))
        XCTAssertFalse(facts.others)
        XCTAssertEqual(ConnectionPath.of(facts).pathCase, .onTheWay)
    }

    func testRunsOfAnotherAppOnlyAreNotProof() async {
        let found = await read([session(garmin, ago(600))])
        let facts = PathGatherer.facts(state(found, runOrigins: [garmin]))
        XCTAssertNil(facts.own)
        XCTAssertNil(facts.arrived)
        XCTAssertEqual(ConnectionPath.of(facts).pathCase, .waiting)
    }

    func testDistanceAloneIsAskedOnlyWithoutSessionsOfTheApp() async {
        let health = "com.apple.health.AB"
        var found = await read(distance: [strava, health])
        XCTAssertTrue(found.distanceOnly(.strava))
        // One read, every source its own answer.
        XCTAssertFalse(found.distanceOnly(.adidas))
        XCTAssertFalse(found.distanceOnly(.garmin))
        found = await read([session(garmin, now)], distance: [strava])
        XCTAssertTrue(found.distanceOnly(.strava))
        XCTAssertFalse(found.distanceOnly(.garmin))
        found = await read([session(strava, now, .yoga)], distance: [strava])
        XCTAssertFalse(found.distanceOnly(.strava))
        // The iPhone counts walking distance all day: it says nothing about an Apple Watch or an unknown watch.
        found = await read(distance: [health])
        for source: RunSource in [.apple, .other] { XCTAssertFalse(found.distanceOnly(source)) }
    }

    func testWhatTheServerHasIsTheSameRunOrAnOlderOne() async {
        let end = ago(600)
        let found = await read([session(strava, end)])
        XCTAssertEqual(PathGatherer.facts(state(found, llegada: llegada(end.addingTimeInterval(40)))).arrived, Arrived(counts: true, minutes: 9))
        XCTAssertEqual(PathGatherer.facts(state(found, llegada: llegada(end.addingTimeInterval(-7200)))).arrived,
                       Arrived(counts: true, older: true, minutes: 130))
    }

    func testThePhonesOwnUploadCountsOnlyWhileTheServerDoesNotAnswer() async {
        let found = await read([session(strava, ago(600))])
        XCTAssertNil(PathGatherer.facts(state(found, runOrigins: [strava])).arrived)
        // The last upload ended before that run: it is a newer one.
        var s = state(found, answered: false, runOrigins: [strava])
        XCTAssertEqual(PathGatherer.facts(s).arrived, Arrived(counts: true))
        s.lastSuccess = ago(3600)
        XCTAssertEqual(PathGatherer.facts(s).arrived, Arrived(counts: true, older: true))
    }

    func testIRanLastsADayAndGoesWhenARunIsSeen() async {
        var s = state(await read())
        s.ranAt = ago(3600)
        XCTAssertTrue(PathGatherer.facts(s).ran)
        XCTAssertEqual(path(s).pathCase, .ranNotSeen)
        s.ranAt = ago(25 * 3600)
        XCTAssertFalse(PathGatherer.facts(s).ran)
        s.ranAt = ago(3600)
        s.read = await read([session(strava, ago(600))])
        XCTAssertFalse(PathGatherer.facts(s).ran)
    }

    func testIRanLastsADayAndGoesWithARunNewerThanTheOneKnownThen() async {
        let old = ago(90_000)
        var tapped = state(await read([session(strava, old)]))
        tapped.ranAt = ago(3600)
        tapped.ranNewest = old
        XCTAssertTrue(PathGatherer.facts(tapped).ran)   // the run that was already there changes nothing
        XCTAssertEqual(path(tapped).pathCase, .ranNotSeen)
        var later = tapped
        later.ranAt = ago(25 * 3600)
        XCTAssertFalse(PathGatherer.facts(later).ran)
        var seen = tapped
        seen.read = await read([session(strava, ago(600))])
        XCTAssertFalse(PathGatherer.facts(seen).ran)
        var there = tapped
        there.llegada = llegada(ago(600))
        XCTAssertFalse(PathGatherer.facts(there).ran)
    }

    func testIRanWithNothingKnownGoesWithTheFirstRunSeen() async {
        var empty = state(await read())
        empty.ranAt = ago(3600)
        XCTAssertTrue(PathGatherer.facts(empty).ran)
        empty.read = await read([session(strava, ago(600))])
        XCTAssertFalse(PathGatherer.facts(empty).ran)
    }

    func testWhatIsKnownWhenTappingIsTheNewerOfThePhoneAndTheServer() async {
        let phone = ago(7200)
        let there = ago(600)
        let onPhone = state(await read([session(strava, phone)]))
        XCTAssertEqual(PathGatherer.newestKnown(onPhone), phone)
        var both = onPhone
        both.llegada = llegada(there)
        XCTAssertEqual(PathGatherer.newestKnown(both), there)
        let another = state(await read([session(garmin, phone)]))
        XCTAssertNil(PathGatherer.newestKnown(another))
    }

    /// Apple never says whether reading was refused: asked, until something can be read.
    func testPermissions() {
        XCTAssertEqual(PathGatherer.permission(asked: [], read: nil), .none)
        XCTAssertEqual(PathGatherer.permission(asked: [.sleep], read: TestRead()), .none)
        XCTAssertEqual(PathGatherer.permission(asked: [.workouts], read: TestRead()), .asked)
        XCTAssertEqual(PathGatherer.permission(asked: [.workouts], read: TestRead(workouts: 1)), .ok)
    }

    func testAGymWorkoutProvesThatWeCanReadButNotThatTheAppSaves() async {
        let found = await read([session(strava, ago(600), .traditionalStrengthTraining)])
        XCTAssertEqual(path(state(found)).pathCase, .waiting)
        XCTAssertEqual(path(state(found)).first, .assumed)
        XCTAssertEqual(path(state(found)).second, .ok)
    }

    func testTheServerAnswerWinsOverTheLastSyncError() {
        XCTAssertEqual(PathGatherer.server(.ok, lastError: "red"), .ok)
        XCTAssertEqual(PathGatherer.server(nil, lastError: "red"), .offline)
        XCTAssertEqual(PathGatherer.server(nil, lastError: "sesion"), .session)
        XCTAssertEqual(PathGatherer.server(nil, lastError: "http_503"), .down)
        XCTAssertNil(PathGatherer.server(nil, lastError: "http_422_x"))
        XCTAssertNil(PathGatherer.server(nil, lastError: nil))
    }

    func testTheStoreKeepsTheChoiceAndForgetsTheAccount() {
        let kv = MemoryKeyValue()
        kv.values["watch.brand"] = "garmin"   // what the brand picker of older versions stored
        let store = PathStore(kv)
        store.migrate(connected: false, now: now)
        XCTAssertEqual(store.source, .garmin)
        store.claim(.garmin, at: now)
        store.setRan(.garmin, at: now, newest: now)
        store.setLlegada(.garmin, llegada(now, counts: false))
        store.queue = (0..<30).map { QueuedReport(at: now, body: "r\($0)") }
        XCTAssertEqual(store.queue.count, 20)
        XCTAssertEqual(store.queue.last?.body, "r29")
        XCTAssertEqual(store.llegada(.garmin)?.counts, false)
        XCTAssertNil(store.llegada(.strava))
        store.clearAccount()
        XCTAssertEqual(store.source, .garmin)
        XCTAssertNil(store.claimedAt(.garmin))
        XCTAssertNil(store.ranAt(.garmin))
        XCTAssertEqual(store.added, [.garmin])
        XCTAssertNil(store.llegada(.garmin))
        XCTAssertTrue(store.queue.isEmpty)
    }
}
