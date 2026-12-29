import Foundation

// Sign-in failures: no attempt ends silently, and each one is reported to `POST /api/app/fallo`.
// Error messages, e-mails, tokens and nonces are never kept or sent.

public enum SignInMethod: String, Equatable { case google, apple, email = "correo" }

public enum SignInStep: String, Equatable { case nonce, provider = "proveedor", server = "servidor" }

/// The deepest error under another one, e.g. `AKAuthenticationError -7026`. Never its message.
public struct InnerError: Equatable {
    public let domain: String
    public let code: Int

    public init(domain: String, code: Int) {
        self.domain = domain
        self.code = code
    }

    public init?(under error: NSError) {
        var deepest: NSError?
        var next = error.userInfo[NSUnderlyingErrorKey] as? NSError
        for _ in 0..<5 {
            guard let found = next else { break }
            deepest = found
            next = found.userInfo[NSUnderlyingErrorKey] as? NSError
        }
        guard let deepest else { return nil }
        self.init(domain: deepest.domain, code: deepest.code)
    }
}

/// Why Google or Apple ended without a token on the phone.
public struct SignInProblem: Equatable {
    public static let cancelledCause = "cancelled"
    public static let unknownCause = "unknown"

    public let cause: String
    public let code: Int?
    /// The error Apple or Google wrapped inside theirs: only its domain and number.
    public var inner: InnerError?
    public var cancelled: Bool { cause == Self.cancelledCause }
    public var unknown: Bool { cause == Self.unknownCause }

    public init(cause: String, code: Int? = nil, inner: InnerError? = nil) {
        self.cause = cause
        self.code = code
        self.inner = inner
    }

    /// The same problem with what `error` wraps, if anything.
    public func wrapping(_ error: NSError) -> SignInProblem {
        SignInProblem(cause: cause, code: code, inner: InnerError(under: error))
    }

    /// NSError code as the server accepts it: absolute value, 0..99999.
    public static func code(of value: Int) -> Int? {
        value.magnitude <= 99_999 ? Int(value.magnitude) : nil
    }

    public static func google(code: Int, cancelled: Bool) -> SignInProblem {
        SignInProblem(cause: cancelled ? cancelledCause : "google_error", code: Self.code(of: code))
    }

    /// `ASAuthorizationError`: only `.canceled` (1001) is a cancellation; `.unknown` (1000) and the rest are failures.
    public static func apple(domain: String, code: Int) -> SignInProblem {
        let cause: String
        if domain != "com.apple.AuthenticationServices.AuthorizationError" {
            cause = "apple_error"
        } else {
            switch code {
            case 1001: cause = cancelledCause
            case 1000: cause = unknownCause
            case 1002: cause = "invalid_response"
            case 1003: cause = "not_handled"
            case 1004: cause = "failed"
            default: cause = "apple_error"
            }
        }
        return SignInProblem(cause: cause, code: Self.code(of: code))
    }
}

public struct SignInReport: Equatable {
    public let method: SignInMethod
    public let step: SignInStep
    public let cause: String
    public let code: Int?
    public let attempt: Int
    public let app: String?
    public let inner: InnerError?
    /// Version of iOS, e.g. `27.3.1`.
    public var system: String?

    public init(method: SignInMethod, step: SignInStep, cause: String, code: Int? = nil, attempt: Int, app: String? = nil,
                inner: InnerError? = nil) {
        self.method = method; self.step = step; self.cause = cause
        self.code = code; self.attempt = attempt; self.app = app; self.inner = inner
    }

    public var fields: [String: Any] {
        var f: [String: Any] = ["plataforma": "ios", "metodo": method.rawValue, "paso": step.rawValue,
                                "causa": cause, "intento": min(max(attempt, 1), 20)]
        if let code, (0...99_999).contains(code) { f["codigo"] = code }
        if let app, app.range(of: #"^[0-9]{1,3}(\.[0-9]{1,3}){1,2}$"#, options: .regularExpression) != nil { f["app"] = app }
        if let system { f["os"] = system }
        if let inner { f["inner_domain"] = inner.domain; f["inner_code"] = inner.code }
        return f
    }

    /// Cause word of a server call that did not work; nil when it did.
    public static func cause<T: Equatable>(of result: ApiResult<T>) -> String? {
        switch result {
        case .ok: return nil
        case .invalid: return "invalid"
        case .limit: return "limit"
        case .offline: return "offline"
        case .timeout: return "timeout"
        case .server, .network: return "server"
        }
    }

    /// E-mail code flow: only timeouts and server failures are reported (not a wrong code or address).
    public static func emailCause<T: Equatable>(of result: ApiResult<T>) -> String? {
        switch result {
        case .timeout, .server, .network: return cause(of: result)
        case .ok, .invalid, .limit, .offline: return nil
        }
    }
}

/// Failures or cancellations in a row, per method, since the screen opened.
public struct SignInAttempts: Equatable {
    private var counts: [SignInMethod: Int] = [:]

    public init() {}

    public mutating func fail(_ method: SignInMethod) -> Int {
        let n = min((counts[method] ?? 0) + 1, 20)
        counts[method] = n
        return n
    }

    public mutating func succeed(_ method: SignInMethod) { counts[method] = nil }
}
