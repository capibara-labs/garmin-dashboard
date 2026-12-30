import XCTest
@testable import AhiCore

private final class Answering: HttpTransport {
    var answer = HttpResponse(status: 200, body: Data())
    var sent: HttpRequest?
    func send(_ request: HttpRequest) async throws -> HttpResponse {
        sent = request
        return answer
    }
}

// Twin of Android `ConnectionReportTest.kt`.
final class ConnectionReportTests: XCTestCase {
    private let now = Date(timeIntervalSince1970: 1_800_000_000)

    private var state: PhoneState {
        var s = PhoneState(source: .strava, now: now)
        s.claimedAt = now.addingTimeInterval(-600)
        s.asked = [.workouts]
        s.connected = true
        s.connectedAt = now.addingTimeInterval(-3600)
        var read = TestRead(workouts: 1, apps: ["com.strava.stravaride", "com.apple.health.1234-ABCD"])
        read.runs["com.strava.stravaride"] = RunSeen(end: now.addingTimeInterval(-300), meters: 5040, seconds: 2476)
        s.read = read
        return s
    }

    private func body(_ reason: ReportReason = .change) -> [String: Any] {
        ReportBody.build(device: ReportDevice(app: "1.1.0", system: "18.1", model: "iPhone15,2", background: true), state: state,
                         path: ConnectionPath.of(PathGatherer.facts(state)), reason: reason,
                         timeline: [TimelineStep(at: now.addingTimeInterval(-90), pathCase: "waiting")], lastError: "http_400_bad thing")
    }

    private func history(_ j: [String: Any]) -> [[Any]] { j["linea"] as? [[Any]] ?? [] }

    func testTheBodyHasTheShapeOfThePlanAndNothingPersonal() throws {
        let j = body()
        XCTAssertEqual(Set(j.keys), ["plataforma", "elegida", "caso", "primero", "segundo", "motivo", "datos", "linea"])
        XCTAssertEqual(j["plataforma"] as? String, "ios")
        XCTAssertEqual(j["elegida"] as? String, "strava")
        XCTAssertEqual(j["caso"] as? String, "on_the_way")
        XCTAssertEqual(j["motivo"] as? String, "cambio")
        XCTAssertEqual(history(j).first?.first as? Int, 90)
        let data = try XCTUnwrap(j["datos"] as? [String: Any])
        XCTAssertEqual((data["nueva"] as? [String: Any])?["hace_min"] as? Int, 5)
        XCTAssertEqual(data["ultimo_error"] as? String, "http_400_bad_thing")
        XCTAssertEqual((data["lectura"] as? [String: Any])?["apps"] as? [String], ["com.strava.stravaride", "com.apple.health"])
        let text = String(data: try JSONSerialization.data(withJSONObject: j), encoding: .utf8)!
        for word in ["km", "distancia_m", "fc", "bpm", "correo"] { XCTAssertFalse(text.contains("\"\(word)\""), word) }
        for value in ["5040", "2476", "1800000000", "1234-ABCD"] { XCTAssertFalse(text.contains(value), value) }
        XCTAssertLessThan(text.utf8.count, 8 * 1024)
    }

    func testTheRequestAndTheAnswer() async throws {
        let transport = Answering()
        let api = AppAPI(base: "https://example.test/", transport: transport)
        let data = try JSONSerialization.data(withJSONObject: body())
        let answer = #"{"ok":true,"llegada":{"app":"com.strava","km":5.04,"duracion_s":2476,"hace_min":3,"cuenta":false,"motivo":"ritmo"}}"#
        transport.answer = HttpResponse(status: 200, body: Data(answer.utf8))
        var reply = await api.reportConnection(body: data, connection: "key1", now: now)
        XCTAssertEqual(reply, .sent(Llegada(app: "com.strava", km: 5.04, durationS: 2476, endedAt: now.addingTimeInterval(-180),
                                            counts: false, reason: "ritmo")))
        XCTAssertEqual(transport.sent?.method, "POST")
        XCTAssertEqual(transport.sent?.url, "https://example.test/api/app/conexion/estado")
        XCTAssertEqual(transport.sent?.headers["X-Ahi-Conexion"], "key1")
        transport.answer = HttpResponse(status: 200, body: Data(#"{"ok":true,"llegada":null}"#.utf8))
        reply = await api.reportConnection(body: data, now: now)
        XCTAssertEqual(reply, .sent(nil))
        XCTAssertEqual(transport.sent?.headers, [:])
        for (code, expected): (Int, ReportReply) in [(404, .refused), (422, .refused), (401, .noSession), (429, .unreachable),
                                                     (500, .unreachable)] {
            transport.answer = HttpResponse(status: code, body: Data())
            reply = await api.reportConnection(body: data, now: now)
            XCTAssertEqual(reply, expected, "\(code)")
        }
    }

    func testChangesWaitForTheConnectionAndGoInOrderWithTheirAge() async throws {
        let store = PathStore(MemoryKeyValue())
        var online = false
        var posted: [[String: Any]] = []
        var clock = now
        let sender = ReportSender(store: store, post: { data in
            guard online else { return .unreachable }
            posted.append((try? JSONSerialization.jsonObject(with: data)) as? [String: Any] ?? [:])
            return .sent(nil)
        }, now: { clock })
        for _ in 0..<25 { _ = await sender.send(body(), keep: true) }
        _ = await sender.send(body(.open), keep: false)
        XCTAssertEqual(store.queue.count, 20)
        online = true
        clock = now.addingTimeInterval(100)
        let reply = await sender.send(body(.test), keep: true)
        XCTAssertEqual(reply, .sent(nil))
        XCTAssertEqual(posted.count, 21)
        XCTAssertEqual(posted.last?["motivo"] as? String, "prueba")
        XCTAssertEqual((history(try XCTUnwrap(posted.first)).first?.first as? NSNumber)?.intValue, 190)
        XCTAssertTrue(store.queue.isEmpty)
    }

    func testAnOlderServerIsSilentAndASignOutDropsTheQueue() async {
        let store = PathStore(MemoryKeyValue())
        _ = await ReportSender(store: store, post: { _ in .refused }).send(body(), keep: true)
        XCTAssertTrue(store.queue.isEmpty)
        _ = await ReportSender(store: store, post: { _ in .unreachable }).send(body(), keep: true)
        store.clearAccount()
        XCTAssertTrue(store.queue.isEmpty)
        let reply = await ReportSender(store: store, post: { _ in
            store.clearAccount()
            return .unreachable
        }).send(body(), keep: true)
        XCTAssertEqual(reply, .refused)
        XCTAssertTrue(store.queue.isEmpty)
    }

    func testTheArrivalIsKeptAndTheTimelineOnlyGrowsOnAChange() async {
        let store = PathStore(MemoryKeyValue())
        let there = Llegada(app: "com.strava", km: 5, durationS: 1800, endedAt: now, counts: true)
        let reporter = ConnectionReporter(store: store, post: { _ in .sent(there) })
        let device = ReportDevice(app: "1", system: "18", model: "iPhone", background: false)
        await reporter.send(state, reason: .change, device: device, lastError: nil)
        await reporter.send(state, reason: .open, device: device, lastError: nil)
        XCTAssertEqual(store.llegada(.strava), there)
        XCTAssertEqual(store.timeline(.strava).map(\.pathCase), ["on_the_way"])
        XCTAssertEqual(store.reported(.strava), "strava:on_the_way:live:ok")
    }

    func testEverySourceOfTheAnswerIsKeptAndAnOlderServerChangesNothing() async throws {
        let transport = Answering()
        let api = AppAPI(base: "https://example.test", transport: transport)
        let answer = #"{"ok":true,"llegada":null,"fuentes":[{"fuente":"garmin","app":"com.garmin.connect.mobile","km":8.2,"#
            + #""duracion_s":3000,"hace_min":60,"cuenta":true,"motivo":null},{"fuente":"unheard","app":"x","hace_min":1}]}"#
        transport.answer = HttpResponse(status: 200, body: Data(answer.utf8))
        let garmin = Llegada(app: "com.garmin.connect.mobile", km: 8.2, durationS: 3000, endedAt: now.addingTimeInterval(-3600), counts: true)
        let reply = await api.reportConnection(body: Data(), now: now)
        XCTAssertEqual(reply, .sent(nil, sources: [SourceArrival(source: .garmin, llegada: garmin)]))

        let store = PathStore(MemoryKeyValue())
        let device = ReportDevice(app: "1", system: "18", model: "iPhone", background: false)
        var next = reply
        let reporter = ConnectionReporter(store: store, post: { _ in next })
        await reporter.send(state, reason: .change, device: device, lastError: nil, tree: ["strava:step1"])
        XCTAssertEqual(store.llegada(.garmin), garmin)   // never added, still kept
        next = .sent(nil)
        await reporter.send(state, reason: .change, device: device, lastError: nil)
        XCTAssertEqual(store.llegada(.garmin), garmin)
        next = .sent(nil, sources: [])
        await reporter.send(state, reason: .change, device: device, lastError: nil)
        XCTAssertNil(store.llegada(.garmin))
    }

    func testTheTreeGoesAsCodes() throws {
        let j = ReportBody.build(device: ReportDevice(app: "1", system: "18", model: "iPhone", background: false), state: state,
                                 path: ConnectionPath.of(PathGatherer.facts(state)), reason: .change, timeline: [], lastError: nil,
                                 tree: (0..<20).map { "garmin:\($0)" })
        XCTAssertEqual((try XCTUnwrap(j["datos"] as? [String: Any])["arbol"] as? [String])?.count, 15)
        XCTAssertNil((body()["datos"] as? [String: Any])?["arbol"])
    }
}
