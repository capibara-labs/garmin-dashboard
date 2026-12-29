import XCTest
@testable import AhiCore

final class SignInReportTests: XCTestCase {
    private final class Fake: HttpTransport {
        var last: HttpRequest?
        var fails = false
        func send(_ request: HttpRequest) async throws -> HttpResponse {
            last = request
            if fails { throw URLError(.notConnectedToInternet) }
            return HttpResponse(status: 204, body: Data())
        }
    }

    func testMapsAppleAndGoogleErrors() {
        let domain = "com.apple.AuthenticationServices.AuthorizationError"
        XCTAssertTrue(SignInProblem.apple(domain: domain, code: 1001).cancelled)
        XCTAssertEqual(SignInProblem.apple(domain: domain, code: 1000), SignInProblem(cause: "unknown", code: 1000))
        XCTAssertFalse(SignInProblem.apple(domain: "other", code: 1001).cancelled)
        XCTAssertEqual(SignInProblem.google(code: -5, cancelled: true), SignInProblem(cause: "cancelled", code: 5))
        XCTAssertEqual(SignInProblem.google(code: -4, cancelled: false), SignInProblem(cause: "google_error", code: 4))
        XCTAssertNil(SignInProblem.code(of: 100_000))
        XCTAssertNil(SignInProblem.code(of: Int.min))
    }

    func testTheDeepestWrappedErrorAndTheSystemTravelInTheReport() {
        let deep = NSError(domain: "AKAuthenticationError", code: -7026)
        let middle = NSError(domain: "Middle", code: 1, userInfo: [NSUnderlyingErrorKey: deep])
        let outer = NSError(domain: "com.apple.AuthenticationServices.AuthorizationError", code: 1000, userInfo: [NSUnderlyingErrorKey: middle])
        var s = EntryState.accepted(); _ = s.begin()
        var r = s.providerEnded(.apple, SignInProblem.apple(domain: outer.domain, code: outer.code).wrapping(outer), app: "1.1.0")
        r.system = "27.3.1"
        XCTAssertEqual(r.fields["inner_domain"] as? String, "AKAuthenticationError")
        XCTAssertEqual(r.fields["inner_code"] as? Int, -7026)
        XCTAssertEqual(r.fields["os"] as? String, "27.3.1")
        XCTAssertNil(SignInProblem(cause: "failed").wrapping(deep).inner)
    }

    func testOnlyApplesUnknownErrorAsksToCheckTheAppleAccount() {
        for (code, shown) in [(1000, EntryFailure.appleUnknown), (1001, .appleCancelled), (1002, .apple), (1004, .apple)] {
            var s = EntryState.accepted(); _ = s.begin()
            _ = s.providerEnded(.apple, .apple(domain: "com.apple.AuthenticationServices.AuthorizationError", code: code), app: nil)
            XCTAssertEqual(s.failure, shown, "\(code)")
        }
    }

    func testCancelledShowsItsMessageAndIsReported() {
        var s = EntryState.accepted(); _ = s.begin()
        let r = s.providerEnded(.apple, SignInProblem(cause: "cancelled", code: 1001), app: "1.1.0")
        XCTAssertEqual(s.failure, .appleCancelled); XCTAssertFalse(s.busy)
        XCTAssertEqual(r, SignInReport(method: .apple, step: .provider, cause: "cancelled", code: 1001, attempt: 1, app: "1.1.0"))
    }

    func testCountsInARowPerMethodAndResetsOnSuccess() {
        var s = EntryState.accepted()
        let timeout = ApiResult<Bool>.timeout
        XCTAssertEqual(s.track(.google, step: .nonce, timeout, app: nil)?.attempt, 1)
        XCTAssertEqual(s.track(.google, step: .server, timeout, app: nil)?.attempt, 2)
        XCTAssertEqual(s.trackEmail(timeout, app: nil)?.attempt, 1)
        XCTAssertNil(s.track(.google, step: .server, ApiResult<Bool>.ok(true), app: nil))
        XCTAssertEqual(s.track(.google, step: .server, timeout, app: nil)?.attempt, 1)
        for _ in 0..<30 { _ = s.attempts.fail(.apple) }
        XCTAssertEqual(s.attempts.fail(.apple), 20)
    }

    func testEmailReportsOnlyTimeoutsAndServerFailures() {
        var s = EntryState.accepted()
        for r in [ApiResult<Bool>.invalid, .limit, .offline, .ok(true)] { XCTAssertNil(s.trackEmail(r, app: nil), "\(r)") }
        XCTAssertEqual(s.trackEmail(ApiResult<Bool>.server, app: nil)?.cause, "server")
        XCTAssertEqual(s.trackEmail(ApiResult<Bool>.network, app: nil)?.cause, "server")
        XCTAssertEqual(s.trackEmail(ApiResult<Bool>.timeout, app: nil)?.cause, "timeout")
    }

    func testPostsTheContractBodyAndSwallowsErrors() async {
        let f = Fake()
        let api = AppAPI(base: "https://ahilallevas.com/", transport: f)
        await api.reportFailure(SignInReport(method: .google, step: .provider, cause: "cancelled", code: 5, attempt: 2, app: "1.1.0"))
        XCTAssertEqual(f.last?.url, "https://ahilallevas.com/api/app/fallo")
        XCTAssertEqual(f.last?.method, "POST")
        XCTAssertEqual(String(data: f.last?.body ?? Data(), encoding: .utf8),
                       #"{"app":"1.1.0","causa":"cancelled","codigo":5,"intento":2,"metodo":"google","paso":"proveedor","plataforma":"ios"}"#)
        f.fails = true
        await api.reportFailure(SignInReport(method: .email, step: .server, cause: "timeout", attempt: 1, app: "dev"))
        XCTAssertFalse(String(data: f.last?.body ?? Data(), encoding: .utf8)!.contains("app\""))
    }
}
