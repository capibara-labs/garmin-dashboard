import Foundation

/// What the person runs with: a phone app (adidas Running, Strava) or a watch (twin of Android `RunSource`). The raw value is
/// the stored choice and the name the server knows: do not rename them. Names and steps live in the string catalog.
public enum RunSource: String, CaseIterable, Sendable {
    case adidas, strava, apple, garmin, samsung, pixel, fitbit, huawei, xiaomi, amazfit, polar, coros, suunto, other

    /// The choices of «What do you run with?», in the order of the screen; the rest are folded under «Other watches».
    public static let phoneApps: [RunSource] = [.adidas, .strava]
    public static let mainWatches: [RunSource] = [.apple, .garmin, .samsung]
    public static let otherWatches: [RunSource] = [.pixel, .fitbit, .polar, .coros, .amazfit, .suunto, .xiaomi, .huawei, .other]

    /// Pixel Watch and Galaxy Watch4 or later do not pair with an iPhone, and the older Samsung ones do not write to Apple Health.
    public var canConnect: Bool { self != .samsung && self != .pixel }
    /// The source's own app must write to Apple Health first (the Apple Watch already does).
    public var needsOwnApp: Bool { self != .apple }
    /// A phone app: only its own workouts prove anything.
    public var isPhoneApp: Bool { self == .adidas || self == .strava }

    /// The app that saves this source's workouts in Apple Health; nil = not known.
    public var app: KnownApp? {
        switch self {
        case .adidas: return .adidas
        case .strava: return .strava
        case .apple: return .apple
        case .garmin: return .garmin
        case .fitbit: return .fitbit
        case .huawei: return .huawei
        case .xiaomi: return .xiaomi
        case .amazfit: return .zepp
        case .polar: return .polar
        case .coros: return .coros
        case .suunto: return .suunto
        case .samsung, .pixel, .other: return nil
        }
    }

    /// Whether a workout saved by `origin` is one of this source. A watch app may be renamed, so an unknown bundle counts
    /// for a watch, but only when it is the only watch of the tree (`alone`): with two it proves neither. For Strava and
    /// adidas Running only their own does.
    public func counts(_ origin: String, alone: Bool = true) -> Bool {
        let known = ConnectModel.knownApp(origin)
        if isPhoneApp || !alone { return app != nil && known == app }
        if known == .strava || known == .adidas { return false }
        return app == nil || known == nil || known == app
    }

    /// The source a bundle identifier belongs to; nil when nobody knows it.
    public static func of(origin: String) -> RunSource? {
        guard let known = ConnectModel.knownApp(origin) else { return nil }
        return allCases.first { $0.app == known }
    }

    /// Someone connected by an older version may have no stored choice: what already arrived says it, when it points to
    /// exactly one source. Nil = ask.
    public static func inferred(origins: [String]) -> RunSource? {
        let found = Set(origins.compactMap { of(origin: $0) })
        return found.count == 1 ? found.first : nil
    }
}
