import Foundation

public enum EntryStep: Equatable { case start, email, code }

public enum EntryFailure: Equatable { case offline, timeout, server, code, limit, email, google, apple, googleCancelled, appleCancelled, appleUnknown }

/// Pure state of the native entry screen (port of the Android `Entrada` state: INICIO -> CORREO -> CODIGO).
public struct EntryState: Equatable {
    public var step: EntryStep = .start
    public var email = ""
    public var code = ""
    public var failure: EntryFailure?
    public var busy = false
    public var resent = false
    public var attempts = SignInAttempts()
    /// The terms checkbox of the first step (App Store guideline 1.2): nothing can sign in until it is ticked.
    public private(set) var termsAccepted = false
    /// A sign-in was tapped without the tick: the screen shows the short message.
    public private(set) var termsMissing = false

    public init() {}

    public var trimmedEmail: String { email.trimmingCharacters(in: .whitespacesAndNewlines) }

    public mutating func toggleTerms() {
        termsAccepted.toggle()
        termsMissing = false
    }

    /// False, asking for the tick, while the terms are not accepted.
    private mutating func requireTerms() -> Bool {
        termsMissing = !termsAccepted
        return termsAccepted
    }

    public mutating func showEmail() {
        guard requireTerms() else { return }
        step = .email; failure = nil
    }
    public mutating func back() { step = .start; failure = nil }
    public mutating func changeEmail() { step = .email; failure = nil }
    public mutating func setEmail(_ text: String) { email = text; failure = nil }
    public mutating func setCode(_ text: String) { code = Startup.codeOnly(text); failure = nil }

    /// Starts a request; false (and nothing changes) while another one runs, or (asking for the tick) without the terms.
    public mutating func begin() -> Bool {
        if busy || !requireTerms() { return false }
        busy = true; failure = nil
        return true
    }

    /// Checks the email before asking for a code; sets `.email` and returns false if it is not valid.
    public mutating func emailIsAskable() -> Bool {
        if Startup.isValidEmail(email) { return true }
        failure = .email
        return false
    }

    /// Checks the 6 digits before signing in; sets `.code` and returns false otherwise.
    public mutating func codeIsComplete() -> Bool {
        if code.count == 6 { return true }
        failure = .code
        return false
    }

    /// Result of asking for a code. `fromCodeStep` = a resend: stay on the code screen and mark it.
    public mutating func codeRequested(_ result: ApiResult<Bool>, fromCodeStep: Bool) {
        busy = false
        switch result {
        case .ok(true):
            if fromCodeStep { resent = true } else { step = .code; code = ""; resent = false }
        case .ok(false): failure = .server
        default: failure = Self.failure(of: result, bad: .server)
        }
    }

    /// Failure to show for a result that is not a success; `bad` is what a 4xx means here.
    public static func failure<T: Equatable>(of result: ApiResult<T>, bad: EntryFailure) -> EntryFailure {
        switch result {
        case .ok, .invalid: return bad
        case .limit: return .limit
        case .offline: return .offline
        case .timeout: return .timeout
        case .server, .network: return .server
        }
    }

    /// Result of signing in; returns the outcome (a session, or «ask first» for a new account) when it worked. `bad` is what a 4xx means here (`.code` or `.google`).
    public mutating func signedIn(_ result: ApiResult<EntryOutcome>, bad: EntryFailure) -> EntryOutcome? {
        busy = false
        switch result {
        case .ok(let s): return s
        default: failure = Self.failure(of: result, bad: bad)
        }
        return nil
    }

    /// Apple ended without a token: a cancel is not silent either (it can hide a real failure), with its own calm message.
    /// `unknown` (error 1000) usually means the iPhone has no Apple Account signed in, so it says where to look.
    public mutating func appleEnded(cancelled: Bool, unknown: Bool = false) {
        busy = false
        failure = cancelled ? .appleCancelled : (unknown ? .appleUnknown : .apple)
    }

    /// A step before the real call failed (e.g. the nonce): stop busy and show why.
    public mutating func failed<T: Equatable>(_ result: ApiResult<T>, bad: EntryFailure) {
        busy = false
        failure = Self.failure(of: result, bad: bad)
    }

    /// Google ended without a token: same rule as Apple.
    public mutating func googleEnded(cancelled: Bool) {
        busy = false
        failure = cancelled ? .googleCancelled : .google
    }

    // MARK: reports

    /// The report of one more failure in a row of `method`.
    public mutating func report(_ method: SignInMethod, step: SignInStep, cause: String, code: Int? = nil, app: String?,
                                inner: InnerError? = nil) -> SignInReport {
        SignInReport(method: method, step: step, cause: cause, code: code, attempt: attempts.fail(method), app: app, inner: inner)
    }

    /// Google or Apple ended without a token: shows the message and returns what to report.
    public mutating func providerEnded(_ method: SignInMethod, _ problem: SignInProblem, app: String?) -> SignInReport {
        if method == .apple { appleEnded(cancelled: problem.cancelled, unknown: problem.unknown) } else { googleEnded(cancelled: problem.cancelled) }
        return report(method, step: .provider, cause: problem.cause, code: problem.code, app: app, inner: problem.inner)
    }

    /// Outcome of a Google or Apple call to our server (`step` = nonce or server): a success ends the streak.
    public mutating func track<T: Equatable>(_ method: SignInMethod, step: SignInStep, _ result: ApiResult<T>, app: String?) -> SignInReport? {
        guard let cause = SignInReport.cause(of: result) else {
            attempts.succeed(method)
            return nil
        }
        return report(method, step: step, cause: cause, app: app)
    }

    /// Same for the e-mail code flow, which only reports timeouts and server failures.
    public mutating func trackEmail<T: Equatable>(_ result: ApiResult<T>, app: String?) -> SignInReport? {
        if case .ok = result { attempts.succeed(.email) }
        return SignInReport.emailCause(of: result).map { report(.email, step: .server, cause: $0, app: app) }
    }
}
