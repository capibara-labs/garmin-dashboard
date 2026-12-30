import XCTest
@testable import AhiCore

// Twin of Android `SourceListTest.kt`.
final class SourceListTests: XCTestCase {
    private let now = Date(timeIntervalSince1970: 1_800_000_000)
    private let strava = "com.strava.stravaride"
    private let garmin = "com.garmin.connect.mobile"
    private let adidas = "com.runtastic.Runtastic"

    private func ago(_ seconds: Double) -> Date { now.addingTimeInterval(-seconds) }

    private func read(_ runs: [String: Double]) -> TestRead {
        var read = TestRead(workouts: runs.count, apps: runs.keys.sorted())
        for (origin, seconds) in runs { read.runs[origin] = RunSeen(end: ago(seconds), meters: 5000, seconds: 1800) }
        return read
    }

    private func there(_ app: String, _ seconds: Double) -> Llegada {
        Llegada(app: app, km: 5, durationS: 1800, endedAt: ago(seconds), counts: true)
    }

    private func phone(connected: Bool = true, read: TestRead? = TestRead()) -> PhoneState {
        var s = PhoneState(source: nil, now: now)
        s.asked = [.workouts]
        s.connected = connected
        s.connectedAt = connected ? ago(86400) : nil
        s.read = read
        return s
    }

    private func cases(_ states: [PhoneState]) -> [String] { SourceList.codes(states) }

    func testWhatArrivesGoesFirstThenTheAddedThenTheDetected() {
        let list = SourceList.of(added: [.strava, .garmin, .adidas], arrived: [.adidas: ago(7200), .polar: ago(60)],
                                 seen: [.coros: ago(9000), .suunto: ago(100), .garmin: ago(10)], uploaded: [.xiaomi, .adidas])
        XCTAssertEqual(list, [.polar, .adidas, .strava, .garmin, .suunto, .coros, .xiaomi])
    }

    func testOnlyKnownPackagesAreDetected() {
        XCTAssertEqual(SourceList.detected(garmin), .garmin)
        XCTAssertEqual(SourceList.detected(adidas), .adidas)
        XCTAssertNil(SourceList.detected("com.example.watch"))
        XCTAssertNil(SourceList.detected("com.stravaclone"))
    }

    func testOneThatDoesNotWorkHereIsNeverNextToOthers() {
        XCTAssertEqual(SourceList.of(added: [.samsung, .garmin], focused: .samsung), [.garmin])
        XCTAssertEqual(SourceList.of(added: [.samsung], focused: .samsung), [.samsung])
        XCTAssertEqual(SourceList.of(added: [], focused: nil), [])
        XCTAssertEqual(SourceList.of(added: [.apple], focused: .apple), [.apple])
    }

    func testOneTakenOutComesBackOnlyWithANewerRun() {
        func tree(arrived: [RunSource: Date] = [:], seen: [RunSource: Date] = [:]) -> [RunSource] {
            SourceList.of(added: [.adidas], arrived: arrived, seen: seen, uploaded: [.garmin], removed: [.garmin: ago(100)])
        }
        XCTAssertEqual(tree(), [.adidas])
        XCTAssertEqual(tree(arrived: [.garmin: ago(200)], seen: [.garmin: ago(300)]), [.adidas])
        XCTAssertEqual(tree(seen: [.garmin: ago(10)]), [.adidas, .garmin])
        XCTAssertEqual(tree(arrived: [.garmin: ago(10)]), [.garmin, .adidas])
    }

    func testAnUnknownPackageProvesAWatchOnlyWhenItIsTheOnlyOne() {
        let unknown = "com.example.watch"
        XCTAssertTrue(SourceList.onlyWatch([.garmin, .adidas, .strava]))
        XCTAssertTrue(RunSource.garmin.counts(unknown, alone: true))
        XCTAssertFalse(SourceList.onlyWatch([.garmin, .other]))
        for watch: RunSource in [.garmin, .other] { XCTAssertFalse(watch.counts(unknown, alone: false)) }
        XCTAssertTrue(RunSource.garmin.counts(garmin, alone: false))

        let store = PathStore(MemoryKeyValue())
        store.add(.garmin)
        var states = SourceList.states(store: store, phone: phone(read: read([unknown: 600])))
        XCTAssertEqual(cases(states), ["garmin:on_the_way"])
        store.add(.polar)
        store.claim(.garmin, at: now)
        store.claim(.polar, at: now)
        states = SourceList.states(store: store, phone: phone(read: read([unknown: 600])))
        XCTAssertEqual(cases(states), ["garmin:waiting", "polar:waiting"])
    }

    func testAnAppPickedInTheOldVersionWithoutItsStepStillAsksForIt() {
        let kv = MemoryKeyValue()
        kv.values["watch.brand"] = "adidas"
        let store = PathStore(kv)
        store.migrate(connected: true, now: now)   // connected by the runs of a Garmin
        XCTAssertEqual(store.added, [.adidas])
        XCTAssertNil(store.claimedAt(.adidas))
    }

    func testTheOldSingleSourceBecomesTheFirstAddedOne() {
        let kv = MemoryKeyValue()
        kv.values["watch.brand"] = "garmin"
        kv.values["path.ran_at"] = String(now.timeIntervalSince1970 - 60)
        kv.values["path.reported"] = "garmin:arrived:live:live"
        let store = PathStore(kv)
        store.migrate(connected: true, now: now)
        store.migrate(connected: false, now: ago(-60))
        XCTAssertEqual(store.added, [.garmin])
        XCTAssertEqual(store.source, .garmin)
        XCTAssertEqual(store.claimedAt(.garmin), now)   // it was connected: it opens as it was
        XCTAssertEqual(store.ranAt(.garmin), ago(60))
        XCTAssertEqual(store.reported(.garmin), "garmin:arrived:live:live")
        XCTAssertNil(kv.values["path.ran_at"])
        store.focus(.polar)   // only detected: looking at it does not add it
        XCTAssertEqual(store.added, [.garmin])
        store.add(.adidas)
        store.add(.adidas)
        XCTAssertEqual(store.added, [.garmin, .adidas])
        XCTAssertNil(store.ranAt(.adidas))
        store.remove(.garmin, at: now)
        XCTAssertEqual(store.added, [.adidas])
        XCTAssertEqual(store.removedAt(.garmin), now)
        store.remove(.adidas, at: now)
        store.migrate(connected: true, now: now)
        XCTAssertEqual(store.added, [])   // empty stays empty: the old choice does not come back
        XCTAssertNil(store.source)
    }

    func testSigningOutAndInKeepsBothSourcesAndTheirRuns() {
        let store = PathStore(MemoryKeyValue())
        for (source, app) in [(RunSource.garmin, garmin), (.adidas, adidas)] {
            store.add(source)
            store.claim(source, at: ago(9000))
            store.setLlegada(source, there(app, 3600))
            store.setRan(source, at: ago(60), newest: ago(120))
            store.setReported(source, "x")
            store.setTimeline(source, [TimelineStep(at: now, pathCase: "arrived")])
        }
        store.remove(.polar, at: now)
        store.clearAccount()
        XCTAssertNil(store.removedAt(.polar))
        XCTAssertEqual(store.added, [.garmin, .adidas])
        XCTAssertEqual(store.source, .adidas)
        for source in store.added {
            XCTAssertNil(store.claimedAt(source))
            XCTAssertNil(store.llegada(source))
            XCTAssertNil(store.ranAt(source))
            XCTAssertNil(store.reported(source))
            XCTAssertTrue(store.timeline(source).isEmpty)
        }

        // Signed in again, permissions still there: the added ones are claimed and the server says what it had.
        for source in store.added { store.claim(source, at: now) }
        store.setLlegada(.garmin, there(garmin, 3600))
        store.setLlegada(.adidas, there(adidas, 3700))
        var states = SourceList.states(store: store, phone: phone(connected: false))
        XCTAssertEqual(cases(states), ["garmin:step2", "adidas:step2"])
        XCTAssertTrue(SourceList.isPaused(states))
        let tree = SourceTree.of(states.compactMap(SourceList.treeSource), focused: store.source)
        XCTAssertEqual(tree.words, [.garmin: .paused, .adidas: .paused])
        XCTAssertEqual(tree.trunk, .off)
        states = SourceList.states(store: store, phone: phone())
        XCTAssertEqual(cases(states), ["garmin:arrived", "adidas:arrived"])
        XCTAssertFalse(SourceList.isPaused(states))
    }

    func testAddingASecondSourceNeverAsksAnythingOfTheFirst() {
        let store = PathStore(MemoryKeyValue())
        store.add(.garmin)
        store.setLlegada(.garmin, there(garmin, 90000))
        store.add(.adidas)
        var states = SourceList.states(store: store, phone: phone(read: read([garmin: 90000])))
        XCTAssertEqual(cases(states), ["garmin:arrived", "adidas:step1"])
        store.claim(.adidas, at: now)
        states = SourceList.states(store: store, phone: phone(read: read([garmin: 90000])))
        XCTAssertEqual(cases(states), ["garmin:arrived", "adidas:waiting"])
    }

    func testASourceThatNeverArrivedIsOnlyToConnectAfterSigningInAgain() {
        let store = PathStore(MemoryKeyValue())
        store.add(.strava)
        store.claim(.strava, at: now)   // the reconnect offer claims every added one
        let states = SourceList.states(store: store, phone: phone(connected: false))
        XCTAssertEqual(SourceTree.of(states.compactMap(SourceList.treeSource), focused: nil).words, [.strava: .toConnect])
        XCTAssertFalse(SourceList.isPaused(states))
    }

    func testAChoiceThatCannotConnectHereIsDrawnAlone() {
        let store = PathStore(MemoryKeyValue())
        store.add(.samsung)
        XCTAssertEqual(cases(SourceList.states(store: store, phone: phone())), ["samsung:incompatible"])
        store.add(.garmin)
        store.source = .samsung
        XCTAssertEqual(cases(SourceList.states(store: store, phone: phone())), ["garmin:step1"])
    }

    func testARunOlderThanThirtyDaysIsGreyAndNotPending() {
        let store = PathStore(MemoryKeyValue())
        store.add(.garmin)
        store.setLlegada(.garmin, there(garmin, 40 * 86400))
        let states = SourceList.states(store: store, phone: phone())
        XCTAssertEqual(cases(states), ["garmin:old"])
        let tree = SourceTree.of(states.compactMap(SourceList.treeSource), focused: nil)
        XCTAssertEqual(tree.words, [.garmin: .old])
        XCTAssertTrue(ConnectionPath.of(PathGatherer.facts(states[0])).pathCase.isGood)
    }

    func testWithNoSourceHealthComesFirstAndTheQuestionOnlyWhenNothingIsFound() {
        var s = phone(connected: false, read: nil)
        s.asked = []
        XCTAssertEqual(ConnectionPath.of(PathGatherer.facts(s)).pathCase, .connectHealth)
        XCTAssertEqual(ConnectionPath.of(PathGatherer.facts(phone(read: nil))).pathCase, .checking)
        XCTAssertEqual(ConnectionPath.of(PathGatherer.facts(phone())).pathCase, .choose)
    }
}
