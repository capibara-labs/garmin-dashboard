import Foundation

/// The path «app or watch -> Apple Health -> Ahí la Llevas» (docs/PLAN_CONECTAR.md). Pure: what the phone knows goes in as
/// `PathFacts`, and out comes the case, how each of the two links looks, and the one action to offer. The authority is
/// apps/shared/connection_cases.json, shared with Android and the web; the Android values exist so the whole table can be checked.
public enum PathPlatform: String, Sendable { case android, ios }

public enum PathHealth: String, Sendable { case ok, unsupported, missing }

/// `asked` is the iPhone, which never says whether reading was refused.
public enum PathPermission: String, Sendable { case none, denied, noDistance = "no_distance", asked, ok }

public enum PathServer: String, Sendable { case ok, offline, down, rejected, session }

/// The newest run or walk of the chosen app that the phone can read.
public struct OwnRun: Equatable, Sendable {
    public var afterConnect: Bool
    public var noDistance: Bool
    public var minutes: Int
    public init(afterConnect: Bool, noDistance: Bool, minutes: Int) {
        self.afterConnect = afterConnect; self.noDistance = noDistance; self.minutes = minutes
    }
}

/// What the server has of the chosen app; `older` = the phone holds a newer run than that one.
public struct Arrived: Equatable, Sendable {
    public var counts: Bool
    public var older: Bool
    public init(counts: Bool, older: Bool = false) { self.counts = counts; self.older = older }
}

public struct PathFacts: Equatable, Sendable {
    public var platform: PathPlatform = .ios
    /// What the person runs with; nil = not picked yet.
    public var source: RunSource?
    public var health: PathHealth = .ok
    /// Whether the chosen app is on the phone; nil = cannot tell.
    public var installed: Bool?
    /// The person said the app's own step is done.
    public var claimed = false
    public var permission: PathPermission = .none
    /// Reading with the app closed; nil = the platform has no such permission.
    public var background: Bool?
    public var connected = false
    /// The test read has answered.
    public var read = false
    public var own: OwnRun?
    /// Runs or walks of other apps are there.
    public var others = false
    /// The chosen app saves distance but no workout.
    public var distanceOnly = false
    /// Nil = nothing is known about the server.
    public var server: PathServer?
    public var arrived: Arrived?
    /// The person said «I ran and it does not show».
    public var ran = false

    public init(source: RunSource? = nil) { self.source = source }
}

/// `live` = proven with a run of theirs.
public enum LinkLook: String, Sendable { case off, assumed, ok, live, broken }

public enum PathAction: String, Sendable {
    case pick, runWithUs = "run_with_us", installHealth = "install_health", changeSource = "change_source", openApp = "open_app"
    case givePermission = "give_permission", retry, healthSettings = "health_settings", steps, reconnect
    case giveBackground = "give_background", none
}

public enum PathCase: String, CaseIterable, Sendable {
    case choose, incompatible, healthUnsupported = "health_unsupported", healthMissing = "health_missing", appMissing = "app_missing"
    case step1, step2, connectFailed = "connect_failed", permissionDenied = "permission_denied"
    case permissionDistance = "permission_distance", account, checking, runWithoutDistance = "run_without_distance"
    case onTheWay = "on_the_way", stuckOffline = "stuck_offline", stuckServer = "stuck_server", stuckUnknown = "stuck_unknown"
    case arrived, arrivedNotCounted = "arrived_not_counted", backgroundOff = "background_off", ready
    case distanceOnly = "distance_only", otherApp = "other_app", ranNotSeen = "ran_not_seen", waiting
    case waitingUnconfirmed = "waiting_unconfirmed"

    /// Nothing for the person to do; anything else is reported once a day.
    public var isGood: Bool { [.arrived, .ready, .waiting, .waitingUnconfirmed, .onTheWay].contains(self) }

    /// «I ran and it does not show» is offered here: what arrived before does not prove that the next one will.
    public var offersRan: Bool { [.waiting, .waitingUnconfirmed, .ready, .arrived, .arrivedNotCounted, .backgroundOff].contains(self) }
}

/// `first` is the link app -> Health, `second` Health -> Ahí la Llevas.
public struct ConnectionPath: Equatable, Sendable {
    public let pathCase: PathCase
    public let first: LinkLook
    public let second: LinkLook
    public let action: PathAction

    private init(_ pathCase: PathCase, _ first: LinkLook, _ second: LinkLook, _ action: PathAction) {
        self.pathCase = pathCase; self.first = first; self.second = second; self.action = action
    }

    /// After this many minutes a run that has not arrived is late.
    public static let lateMinutes = 30

    public static func of(_ f: PathFacts) -> ConnectionPath {
        guard let source = f.source else { return .init(.choose, .off, .off, .pick) }
        let android = f.platform == .android
        // A Pixel Watch does not pair with an iPhone either; the shared table only names the other two.
        if (source == .apple && android) || ((source == .samsung || source == .pixel) && !android) {
            return .init(.incompatible, .broken, .off, .runWithUs)
        }
        switch f.health {
        case .unsupported: return .init(.healthUnsupported, .off, .broken, .runWithUs)
        case .missing: return .init(.healthMissing, .off, .broken, .installHealth)
        case .ok: break
        }
        if f.permission == .denied { return .init(.permissionDenied, .assumed, .broken, .healthSettings) }
        if f.permission == .none || !f.connected { return notConnected(f, source) }
        if f.permission == .noDistance { return .init(.permissionDistance, .assumed, .broken, .givePermission) }
        if f.server == .rejected || f.server == .session {
            let first: LinkLook = f.arrived != nil || f.own?.afterConnect == true ? .live : f.own != nil ? .ok : .assumed
            return .init(.account, first, .broken, .reconnect)
        }
        if !f.read { return .init(.checking, .assumed, .assumed, .none) }
        return withRuns(f) ?? withoutRuns(f)
    }

    private static func notConnected(_ f: PathFacts, _ source: RunSource) -> ConnectionPath {
        // Permission is there and only the key is missing: asking for it failed.
        if f.permission != .none {
            if f.server == .offline || f.server == .down { return .init(.connectFailed, .assumed, .broken, .retry) }
            if f.server == .rejected || f.server == .session { return .init(.account, .assumed, .broken, .reconnect) }
        }
        if f.installed == false { return .init(.appMissing, .broken, .off, .changeSource) }
        // An Apple Watch saves to Apple Health on its own.
        let automatic = source == .apple && f.platform == .ios
        if !f.claimed && !automatic { return .init(.step1, .off, .off, .openApp) }
        return .init(.step2, .assumed, .off, .givePermission)
    }

    /// A run of the chosen app, on the phone or on the server; nil = none anywhere.
    private static func withRuns(_ f: PathFacts) -> ConnectionPath? {
        if f.own?.noDistance == true { return .init(.runWithoutDistance, .broken, .ok, .steps) }
        if let own = f.own, own.afterConnect, f.arrived == nil || f.arrived?.older == true {
            if f.server == .offline { return stuck(.stuckOffline) }
            if f.server == .down { return stuck(.stuckServer) }
            if own.minutes > lateMinutes { return stuck(.stuckUnknown) }
            return .init(.onTheWay, .live, .ok, .none)
        }
        // A newer run waiting or stuck wins (above); otherwise what was there before does not answer «I ran and it does not show».
        if f.ran && (f.own != nil || f.arrived != nil) { return .init(.ranNotSeen, .broken, .ok, .steps) }
        if let arrived = f.arrived {
            if !arrived.counts { return .init(.arrivedNotCounted, .live, .live, .none) }
            if f.background == false { return .init(.backgroundOff, .live, .live, .giveBackground) }
            return .init(.arrived, .live, .live, .none)
        }
        return f.own == nil ? nil : .init(.ready, .ok, .ok, .none)
    }

    private static func withoutRuns(_ f: PathFacts) -> ConnectionPath {
        // An iPhone that sees nothing at all cannot tell «there is nothing» from «you said no».
        let unconfirmed = f.permission == .asked
        let health: LinkLook = unconfirmed ? .assumed : .ok
        if f.installed == false { return .init(.appMissing, .broken, .ok, .changeSource) }
        if f.distanceOnly { return .init(.distanceOnly, .broken, .ok, .steps) }
        if f.others { return .init(.otherApp, .broken, .ok, .changeSource) }
        if f.ran { return .init(.ranNotSeen, .broken, health, .steps) }
        if unconfirmed { return .init(.waitingUnconfirmed, .assumed, .assumed, .none) }
        return .init(.waiting, .assumed, .ok, .none)
    }

    private static func stuck(_ pathCase: PathCase) -> ConnectionPath { .init(pathCase, .live, .broken, .retry) }
}
