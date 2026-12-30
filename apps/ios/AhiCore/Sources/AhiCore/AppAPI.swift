import Foundation
import CryptoKit

/// Outcome of a call to the app API (port of Android `Resultado`).
public enum ApiResult<T: Equatable>: Equatable {
    case ok(T)
    /// 4xx: wrong or expired code, invalid token.
    case invalid
    /// 429: too many attempts.
    case limit
    /// No internet reachable (no connection, cellular data off for the app, connection lost, DNS/host unreachable).
    case offline
    /// The request timed out.
    case timeout
    /// The server answered with something unusable: 5xx, a redirect, or a body that cannot be read.
    case server
    /// Any other transport failure. Never a success.
    case network
}

public struct Session: Equatable {
    public let value: String
    public let isNew: Bool
    public init(value: String, isNew: Bool) { self.value = value; self.isNew = isNew }
}

/// Answer of a sign-in call: a session, or `.newAccount(path)` = this sign-in would create an account, so the app shows the
/// site's «¿Es tu primera vez?» page (`/cuenta/nueva/<token>`) in a web view (docs/CONTRATO_APP.md, `nuevo_ok`).
public enum EntryOutcome: Equatable {
    case session(Session)
    case newAccount(path: String, cookie: RegistrationCookie)
}

/// The cookie the app sets in its web view BEFORE opening the question page: it binds the registration to this device,
/// so a link forwarded to anyone else is refused by the server.
public struct RegistrationCookie: Equatable {
    public let name: String
    public let value: String
    public let maxAge: Int
    public let secure: Bool
    public init(name: String, value: String, maxAge: Int, secure: Bool) { self.name = name; self.value = value; self.maxAge = maxAge; self.secure = secure }
}

public struct HttpRequest: Equatable {
    public let method: String
    public let url: String
    public let body: Data?
    /// Extra request headers (e.g. the connection key of an upload).
    public let headers: [String: String]
    public init(method: String, url: String, body: Data?, headers: [String: String] = [:]) {
        self.method = method; self.url = url; self.body = body; self.headers = headers
    }
}

public struct HttpResponse: Equatable {
    public let status: Int
    public let body: Data
    public init(status: Int, body: Data) { self.status = status; self.body = body }
}

/// Sends one request. The real one wraps `URLSession`; tests inject a fake. Throws when there is no connection.
public protocol HttpTransport {
    func send(_ request: HttpRequest) async throws -> HttpResponse
}

/// Client of `/api/app/` entry calls (docs/CONTRATO_APP.md section 3; port of Android `ApiApp`).
public struct AppAPI {
    let base: String
    let transport: HttpTransport
    /// The random value of this phone, sent with the sign-in code calls so nobody else can use up its codes. nil = not sent.
    let mark: String?

    public init(base: String, transport: HttpTransport, mark: String? = nil) {
        self.base = base.hasSuffix("/") ? String(base.dropLast()) : base
        self.transport = transport
        self.mark = mark
    }

    /// SHA-256 as lowercase hex: what the app gives Apple as `request.nonce` (the server compares the token's claim to it).
    public static func sha256Hex(_ text: String) -> String {
        SHA256.hash(data: Data(text.utf8)).map { String(format: "%02x", $0) }.joined()
    }

    // MARK: request building (pure)

    public func nonceRequest() -> HttpRequest { HttpRequest(method: "GET", url: base + "/api/app/nonce", body: nil) }

    public func codeRequest(email: String, language: String) -> HttpRequest {
        post("/api/app/codigo", marked(["correo": email, "idioma": language, "nuevo_ok": true]))
    }

    public func enterRequest(email: String, code: String, termsAccepted: Bool = false) -> HttpRequest {
        post("/api/app/entrar", marked(withTerms(["correo": email, "codigo": code, "nuevo_ok": true], termsAccepted)))
    }

    /// `reglas: true` = the person ticked the terms checkbox of the entry screen.
    private func withTerms(_ body: [String: Any], _ accepted: Bool) -> [String: Any] {
        accepted ? body.merging(["reglas": true]) { old, _ in old } : body
    }

    private func marked(_ body: [String: Any]) -> [String: Any] {
        guard let mark else { return body }
        return body.merging(["navegador": mark]) { old, _ in old }
    }

    public func googleRequest(idToken: String, nonce: String, termsAccepted: Bool = false) -> HttpRequest {
        post("/api/app/google", withTerms(["id_token": idToken, "nonce": nonce, "nuevo_ok": true], termsAccepted))
    }

    public func appleRequest(identityToken: String, nonce: String, name: AppleName = AppleName(),
                             termsAccepted: Bool = false) -> HttpRequest {
        var body: [String: Any] = ["identity_token": identityToken, "nonce": nonce, "nuevo_ok": true]
        if let given = name.given { body["nombre"] = given }
        if let family = name.family { body["apellido"] = family }
        return post("/api/app/apple", withTerms(body, termsAccepted))
    }

    /// End of the «¿Es tu primera vez?» flow: trades the one-use `liga` of `/app/listo?c=` for the session.
    public func handoffRequest(liga: String) -> HttpRequest { post("/api/app/liga", ["liga": liga]) }

    /// Tells the server that a sign-in failed (`POST /api/app/fallo`, no session, always 204).
    public func failureRequest(_ report: SignInReport) -> HttpRequest { post("/api/app/fallo", report.fields) }

    /// Standard activity batch (`POST /api/app/actividades`, web/sources/standard.py); the transport carries the `sesion` cookie.
    /// With the connection key as `X-Ahi-Conexion` when there is one.
    public func activitiesRequest(body: Data, connection: String? = nil) -> HttpRequest {
        HttpRequest(method: "POST", url: base + "/api/app/actividades", body: body,
                    headers: connection.map { [Self.connectionHeader: $0] } ?? [:])
    }

    /// Sleep intervals and HRV samples (`POST /api/app/sueno`, docs/historial/PLAN_SUENO.md); same session and connection key.
    public func sleepRequest(body: Data, connection: String? = nil) -> HttpRequest {
        HttpRequest(method: "POST", url: base + "/api/app/sueno", body: body,
                    headers: connection.map { [Self.connectionHeader: $0] } ?? [:])
    }

    public static let connectionHeader = "X-Ahi-Conexion"

    /// Creates the key of this account's Health connection (`POST /api/app/conexion`; returned once, the server keeps its hash).
    public func connectionRequest() -> HttpRequest { post("/api/app/conexion", [:]) }

    /// Revokes the key (`POST /api/app/conexion/revocar`, idempotent); the session is the cookie of the transport.
    public func revokeConnectionRequest(key: String) -> HttpRequest {
        HttpRequest(method: "POST", url: base + "/api/app/conexion/revocar", body: Data("{}".utf8), headers: [Self.connectionHeader: key])
    }

    /// The app can read the watch's workouts on this phone (`POST /api/app/reloj-visto`, idempotent; nothing is uploaded).
    public func watchSeenRequest(key: String) -> HttpRequest {
        HttpRequest(method: "POST", url: base + "/api/app/reloj-visto", body: Data("{}".utf8), headers: [Self.connectionHeader: key])
    }

    /// Where the «connect» path stands (web/sources/connection_reports.py). The key is optional: most failures happen before it.
    public func reportRequest(body: Data, connection: String? = nil) -> HttpRequest {
        HttpRequest(method: "POST", url: base + "/api/app/conexion/estado", body: body,
                    headers: connection.map { [Self.connectionHeader: $0] } ?? [:])
    }

    public func reportConnection(body: Data, connection: String? = nil, now: Date = Date()) async -> ReportReply {
        do { return Self.interpretReport(try await transport.send(reportRequest(body: body, connection: connection)), now: now) }
        catch { return .unreachable }
    }

    public static func interpretReport(_ r: HttpResponse, now: Date) -> ReportReply {
        switch r.status {
        case 200..<300:
            guard let json = (try? JSONSerialization.jsonObject(with: r.body)) as? [String: Any] else { return .unreachable }
            let sources = (json["fuentes"] as? [[String: Any]]).map { list in
                list.compactMap { entry -> SourceArrival? in
                    guard let source = (entry["fuente"] as? String).flatMap(RunSource.init(rawValue:)),
                          let found = llegada(entry, now: now) else { return nil }
                    return SourceArrival(source: source, llegada: found)
                }
            }
            return .sent((json["llegada"] as? [String: Any]).flatMap { llegada($0, now: now) }, sources: sources)
        case 401, 403: return .noSession
        case 429: return .unreachable
        case 400..<500: return .refused
        default: return .unreachable
        }
    }

    /// `llegada` or one of `fuentes`; `hace_min` counts from the end of that run.
    private static func llegada(_ o: [String: Any], now: Date) -> Llegada? {
        guard let app = o["app"] as? String else { return nil }
        func number(_ k: String) -> NSNumber? { o[k] as? NSNumber }
        return Llegada(app: app, km: number("km")?.doubleValue ?? 0, durationS: number("duracion_s")?.intValue ?? 0,
                       endedAt: now.addingTimeInterval(-Double(number("hace_min")?.intValue ?? 0) * 60),
                       counts: number("cuenta")?.boolValue ?? true, reason: o["motivo"] as? String)
    }

    /// Registers this phone's APNs token (`POST /api/app/dispositivo`); `environment` = "production" | "sandbox".
    public func deviceRequest(token: String, environment: String) -> HttpRequest {
        post("/api/app/dispositivo", ["token_apns": token, "plataforma": "ios", "entorno": environment])
    }

    /// Removes it on sign-out (`DELETE /api/app/dispositivo`).
    public func deleteDeviceRequest(token: String) -> HttpRequest {
        HttpRequest(method: "DELETE", url: base + "/api/app/dispositivo",
                    body: try? JSONSerialization.data(withJSONObject: ["token_apns": token], options: [.sortedKeys]))
    }

    private func post(_ path: String, _ fields: [String: Any]) -> HttpRequest {
        HttpRequest(method: "POST", url: base + path,
                    body: try? JSONSerialization.data(withJSONObject: fields, options: [.sortedKeys]))
    }

    // MARK: response parsing (pure)

    public static func parseNonce(_ json: [String: Any]) -> String? {
        (json["nonce"] as? String).flatMap { $0.isEmpty ? nil : $0 }
    }

    public static func parseSession(_ json: [String: Any]) -> Session? {
        guard let v = json["sesion"] as? String, !v.isEmpty else { return nil }
        return Session(value: v, isNew: json["nuevo"] as? Bool ?? false)
    }

    /// `{estado: "nuevo", url}` (only a path under `/cuenta/nueva/`) or a normal `{sesion, nuevo}`.
    public static func parseEntry(_ json: [String: Any]) -> EntryOutcome? {
        if (json["estado"] as? String) == "nuevo" {
            guard let path = json["url"] as? String, path.hasPrefix("/cuenta/nueva/"),
                  let c = json["cookie"] as? [String: Any], (c["name"] as? String) == "registro_nuevo",
                  let value = c["value"] as? String, !value.isEmpty,
                  value.allSatisfy({ $0.isLetter || $0.isNumber || $0 == "-" || $0 == "_" }) else { return nil }
            return .newAccount(path: path, cookie: RegistrationCookie(
                name: "registro_nuevo", value: value, maxAge: (c["max_age"] as? Int) ?? 1800, secure: (c["secure"] as? Bool) ?? true))
        }
        return parseSession(json).map { .session($0) }
    }

    /// Maps a thrown transport error: offline-like URLErrors -> offline, timedOut -> timeout, anything else -> network.
    public static func classify<T: Equatable>(_ error: Error) -> ApiResult<T> {
        guard let e = error as? URLError else { return .network }
        switch e.code {
        case .timedOut: return .timeout
        case .notConnectedToInternet, .networkConnectionLost, .dataNotAllowed, .internationalRoamingOff, .callIsActive,
             .cannotFindHost, .cannotConnectToHost, .dnsLookupFailed:
            return .offline
        default: return .network
        }
    }

    /// Maps status and body: 429 -> limit, other 4xx -> invalid, 2xx with a readable body -> ok, everything else
    /// (5xx, 3xx, status 0, unreadable body) -> server. Never ok without a 2xx.
    public static func interpret<T: Equatable>(_ r: HttpResponse, read: ([String: Any]) -> T?) -> ApiResult<T> {
        switch r.status {
        case 429: return .limit
        case 400..<500: return .invalid
        case 200..<300:
            let json: [String: Any]
            if r.body.allSatisfy({ $0 == 0x20 || $0 == 0x0A }) { json = [:] }
            else if let j = (try? JSONSerialization.jsonObject(with: r.body)) as? [String: Any] { json = j }
            else { return .server }
            return read(json).map(ApiResult.ok) ?? .server
        default: return .server
        }
    }

    /// Tells apart what a retry can fix (network, 429, 5xx, expired session) from a refused body (422, 413...).
    /// `avisar` keeps only visible runs and walks (port of Android `subirActividades`).
    public static func interpretUpload(_ r: HttpResponse) -> UploadResult {
        switch r.status {
        case 200..<300:
            let json: [String: Any]
            if r.body.allSatisfy({ $0 == 0x20 || $0 == 0x0A }) { json = [:] }
            else if let j = (try? JSONSerialization.jsonObject(with: r.body)) as? [String: Any] { json = j }
            else { return .retry("respuesta") }
            let items = (json["avisar"] as? [[String: Any]] ?? []).compactMap { i -> NewActivity? in
                guard let t = i["tipo"] as? String, t == "correr" || t == "caminar", let km = (i["km"] as? NSNumber)?.doubleValue else { return nil }
                return NewActivity(t, km)
            }
            let config = SyncConfig.parse(json)   // `fuentes.releer` wins over the top-level `releer`
            return .ok(items, rescan: config.rescan, config: config.fromServer ? config : nil)
        case 401, 403: return .retry("sesion")
        case 409 where uploadError(r) == "otra_cuenta": return .otherAccount
        case 429: return .retry("limite")
        case 400..<500:
            let error = uploadError(r)
            return .rejected("http_\(r.status)_" + error.prefix(20))
        default: return .retry("http_\(r.status)")
        }
    }

    /// `releer: {id, dias}` of an answer; nil when absent or malformed (old servers).
    public static func rescanRequest(_ json: [String: Any]) -> RescanRequest? {
        guard let r = json["releer"] as? [String: Any], let id = (r["id"] as? NSNumber)?.intValue,
              let days = (r["dias"] as? NSNumber)?.intValue else { return nil }
        return RescanRequest(id: id, days: days)
    }

    private static func uploadError(_ r: HttpResponse) -> String {
        ((try? JSONSerialization.jsonObject(with: r.body)) as? [String: Any])?["error"] as? String ?? ""
    }

    // MARK: calls

    /// Uploads one standard batch; never throws (network trouble is `.retry("red")`).
    public func uploadActivities(_ body: [String: Any], connection: String? = nil) async -> UploadResult {
        guard let data = try? JSONSerialization.data(withJSONObject: body) else { return .rejected("cuerpo") }
        do { return Self.interpretUpload(try await transport.send(activitiesRequest(body: data, connection: connection))) } catch { return .retry("red") }
    }

    /// Uploads sleep and HRV; answered and classified like an activity batch.
    public func uploadSleep(_ body: [String: Any], connection: String? = nil) async -> UploadResult {
        guard let data = try? JSONSerialization.data(withJSONObject: body) else { return .rejected("cuerpo") }
        do { return Self.interpretUpload(try await transport.send(sleepRequest(body: data, connection: connection))) } catch { return .retry("red") }
    }

    /// The new connection key; anything but a 2xx with a key is not a connection (offline, signed out...).
    public func createConnection() async -> ApiResult<String> {
        await call(connectionRequest()) { ($0["conexion"] as? String).flatMap { $0.isEmpty ? nil : $0 } }
    }

    public func revokeConnection(key: String) async -> ApiResult<Bool> {
        await call(revokeConnectionRequest(key: key)) { _ in true }
    }

    /// Would an upload with this key be accepted? Nothing is written («Test my connection»).
    public func checkConnection(key: String) async -> ServerAnswer {
        let request = HttpRequest(method: "POST", url: base + "/api/app/conexion/probar", body: Data("{}".utf8), headers: [Self.connectionHeader: key])
        let answer: ApiResult<Bool> = await call(request) { _ in true }
        switch answer {
        case .ok: return .ok
        case .invalid: return .rejected
        case .offline, .timeout, .network: return .offline
        case .limit, .server: return .down
        }
    }

    public func watchSeen(key: String) async -> ApiResult<Bool> {
        await call(watchSeenRequest(key: key)) { _ in true }
    }

    func call<T: Equatable>(_ request: HttpRequest, read: ([String: Any]) -> T?) async -> ApiResult<T> {
        do { return Self.interpret(try await transport.send(request), read: read) } catch { return Self.classify(error) }
    }

    /// Best effort: every error is ignored (offline = lost), the screen already shows the failure.
    public func reportFailure(_ report: SignInReport) async {
        _ = try? await transport.send(failureRequest(report))
    }

    public func nonce() async -> ApiResult<String> { await call(nonceRequest(), read: Self.parseNonce) }

    /// The server always answers 200 `{"ok": true}` (it does not reveal whether the email exists). Only that counts as
    /// sent: any other body, status or error is not a success.
    public func requestCode(email: String, language: String) async -> ApiResult<Bool> {
        await call(codeRequest(email: email, language: language)) { ($0["ok"] as? Bool) == true ? true : nil }
    }

    public func enter(email: String, code: String, termsAccepted: Bool = false) async -> ApiResult<EntryOutcome> {
        await call(enterRequest(email: email, code: code, termsAccepted: termsAccepted), read: Self.parseEntry)
    }

    public func handoff(liga: String) async -> ApiResult<Session> {
        await call(handoffRequest(liga: liga), read: Self.parseSession)
    }

    /// `nonce` is the raw one from `nonce()`; Apple got `AppAPI.sha256Hex(nonce)`.
    public func apple(identityToken: String, nonce: String, name: AppleName = AppleName(),
                      termsAccepted: Bool = false) async -> ApiResult<EntryOutcome> {
        await call(appleRequest(identityToken: identityToken, nonce: nonce, name: name, termsAccepted: termsAccepted),
                   read: Self.parseEntry)
    }

    public func google(idToken: String, nonce: String, termsAccepted: Bool = false) async -> ApiResult<EntryOutcome> {
        await call(googleRequest(idToken: idToken, nonce: nonce, termsAccepted: termsAccepted), read: Self.parseEntry)
    }
}
