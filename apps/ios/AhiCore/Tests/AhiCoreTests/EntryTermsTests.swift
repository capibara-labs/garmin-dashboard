import XCTest
@testable import AhiCore

extension EntryState {
    /// The state after ticking the terms, where every sign-in starts.
    static func accepted() -> EntryState {
        var state = EntryState()
        state.toggleTerms()
        return state
    }
}

final class EntryTermsTests: XCTestCase {
    func testNothingStartsUntilTheTermsAreTicked() {
        var s = EntryState()
        XCTAssertFalse(s.termsAccepted); XCTAssertFalse(s.termsMissing)
        XCTAssertFalse(s.begin())   // Apple and Google start here
        XCTAssertFalse(s.busy); XCTAssertTrue(s.termsMissing)
        s.showEmail()
        XCTAssertEqual(s.step, .start); XCTAssertTrue(s.termsMissing)
    }
    func testTickingClearsTheMessageAndLetsEveryMethodStart() {
        var s = EntryState()
        _ = s.begin()
        s.toggleTerms()
        XCTAssertTrue(s.termsAccepted); XCTAssertFalse(s.termsMissing)
        s.showEmail(); XCTAssertEqual(s.step, .email)
        XCTAssertTrue(s.begin()); XCTAssertTrue(s.busy)
    }
    func testUntickingBlocksAgain() {
        var s = EntryState.accepted()
        s.toggleTerms()
        XCTAssertFalse(s.begin()); XCTAssertTrue(s.termsMissing)
    }
}

final class TermsAndNameRequestTests: XCTestCase {
    private let api = AppAPI(base: "https://ahilallevas.com", transport: AppAPITests.Fake())
    private func body(_ request: HttpRequest) -> NSDictionary {
        ((try? JSONSerialization.jsonObject(with: request.body ?? Data())) as? NSDictionary) ?? [:]
    }

    func testTheThreeSignInsSayTheTermsWereAccepted() {
        for request in [api.enterRequest(email: "a@b.com", code: "1", termsAccepted: true),
                        api.googleRequest(idToken: "t", nonce: "n", termsAccepted: true),
                        api.appleRequest(identityToken: "t", nonce: "n", termsAccepted: true)] {
            XCTAssertEqual(body(request)["reglas"] as? Bool, true, request.url)
        }
        XCTAssertNil(body(api.googleRequest(idToken: "t", nonce: "n"))["reglas"])
    }
    func testAppleSendsTheNameOnlyWhenThereIsOne() {
        let both = body(api.appleRequest(identityToken: "t", nonce: "n", name: AppleName(given: " Ana ", family: "Ruiz")))
        XCTAssertEqual(both["nombre"] as? String, "Ana"); XCTAssertEqual(both["apellido"] as? String, "Ruiz")
        let none = body(api.appleRequest(identityToken: "t", nonce: "n", name: AppleName(given: "", family: "  ")))
        XCTAssertNil(none["nombre"]); XCTAssertNil(none["apellido"])
    }
}

final class PendingAppleNamesTests: XCTestCase {
    private let suite = "PendingAppleNamesTests"
    private var names: PendingAppleNames!

    override func setUp() {
        let defaults = UserDefaults(suiteName: suite)!
        defaults.removePersistentDomain(forName: suite)
        names = PendingAppleNames(defaults: defaults)
    }
    override func tearDown() { UserDefaults(suiteName: suite)?.removePersistentDomain(forName: suite) }

    func testTheNameSurvivesAFailedTryForThatUserOnly() {
        let ana = AppleName(given: "Ana", family: "Ruiz")
        XCTAssertEqual(names.nameToSend(ana, user: "u1"), ana)
        XCTAssertEqual(names.nameToSend(AppleName(), user: "u1"), ana)   // Apple gives nothing the second time
        XCTAssertTrue(names.nameToSend(AppleName(), user: "u2").isEmpty)
    }
    func testASessionForgetsTheName() {
        _ = names.nameToSend(AppleName(given: "Ana"), user: "u1")
        names.answered(.ok(.session(Session(value: "s", isNew: false))), user: "u1")
        XCTAssertTrue(names.nameToSend(AppleName(), user: "u1").isEmpty)
    }
    func testTheQuestionPageAndFailuresKeepTheName() {
        let ana = AppleName(given: "Ana")
        _ = names.nameToSend(ana, user: "u1")
        let cookie = RegistrationCookie(name: "registro_nuevo", value: "v", maxAge: 60, secure: true)
        for result: ApiResult<EntryOutcome> in [.ok(.newAccount(path: "/cuenta/nueva/a", cookie: cookie)), .offline, .invalid, .server] {
            names.answered(result, user: "u1")
            XCTAssertEqual(names.nameToSend(AppleName(), user: "u1"), ana, "\(result)")
        }
    }
}
