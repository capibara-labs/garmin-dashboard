import Foundation

/// The watches the «Connect your watch» screen explains on iPhone. The names and steps live in the string catalog (`watch.<brand>.*`).
public enum WatchBrand: String, CaseIterable, Sendable {
    case apple, garmin, samsung, fitbit, huawei, xiaomi, amazfit, polar, coros, suunto, other

    /// Pixel Watch and Galaxy Watch4 or later do not pair with an iPhone, and the older Samsung ones do not write to Apple Health.
    public var canConnect: Bool { self != .samsung }
    /// The watch's own app must write to Apple Health first (the Apple Watch already does).
    public var needsOwnApp: Bool { self != .apple }

    /// The app that saves this watch's workouts in Apple Health; nil = any app counts.
    public var app: KnownApp? {
        switch self {
        case .apple: return .apple
        case .garmin: return .garmin
        case .fitbit: return .fitbit
        case .huawei: return .huawei
        case .xiaomi: return .xiaomi
        case .amazfit: return .zepp
        case .polar: return .polar
        case .coros: return .coros
        case .suunto: return .suunto
        case .samsung, .other: return nil
        }
    }
}

/// Where the path watch → Apple Health → this app stands, from what was uploaded and what the test read sees in Apple Health.
public enum WatchVerdict: Equatable, Sendable {
    /// The test read has not answered yet.
    case reading
    /// A workout was uploaded: the whole path works. The apps it came from.
    case arrived([String])
    /// Nothing uploaded yet, but Apple Health holds workouts of the watch's app and we can read them: both permissions work.
    case seen([String])
    /// Apple Health holds workouts, but only of other known apps: the watch's own app is not saving there.
    case otherApps([String])
    /// No workout of the last 30 days can be read.
    case nothing
}

/// Before the permissions: which watch, and what to turn on in its own app.
public enum SetupStage: Equatable, Sendable { case brands, guide, permissions }

public struct SetupPosition: Equatable, Sendable {
    public let step: Int
    public let total: Int
    public init(_ step: Int, _ total: Int) { self.step = step; self.total = total }
}

/// Port of Android `WatchSetup`.
public enum WatchSetup {
    public static func afterPicking(_ brand: WatchBrand) -> SetupStage { brand.needsOwnApp ? .guide : .permissions }

    /// «Step n of m»: own app (if any), permissions, test.
    public static func permissionsPosition(_ brand: WatchBrand) -> SetupPosition { brand.needsOwnApp ? SetupPosition(2, 3) : SetupPosition(1, 2) }
    public static func testPosition(_ brand: WatchBrand) -> SetupPosition { brand.needsOwnApp ? SetupPosition(3, 3) : SetupPosition(2, 2) }

    /// Only a workout that arrived proves the whole path; granted permissions do not.
    public static func proven(origins: [String]) -> Bool { !origins.isEmpty }

    /// An app nobody knows counts for the watch (a wrong «it is not saving» would send the person in circles).
    public static func verdict(brand: WatchBrand?, origins: [String], read: TestRead?) -> WatchVerdict {
        if proven(origins: origins) { return .arrived(origins) }
        guard let read else { return .reading }
        if read.workouts == 0 { return .nothing }
        guard let wanted = brand?.app else { return .seen(read.apps) }
        let own = read.apps.filter { app in ConnectModel.knownApp(app).map { $0 == wanted } ?? true }
        return own.isEmpty ? .otherApps(read.apps) : .seen(own)
    }

    /// Connecting again skips the watch's own steps only when we know which watch it is.
    public static func offerStage(reconnect: Bool, brand: WatchBrand?) -> SetupStage { reconnect && brand != nil ? .permissions : .brands }

    /// The connection is done: nothing left for the person to do.
    public static func done(_ verdict: WatchVerdict) -> Bool {
        switch verdict {
        case .arrived, .seen: return true
        default: return false
        }
    }
}
