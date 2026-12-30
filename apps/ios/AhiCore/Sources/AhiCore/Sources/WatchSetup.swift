import Foundation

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
    public static func afterPicking(_ brand: RunSource) -> SetupStage { brand.needsOwnApp ? .guide : .permissions }

    /// «Step n of m»: own app (if any), permissions, test.
    public static func permissionsPosition(_ brand: RunSource) -> SetupPosition { brand.needsOwnApp ? SetupPosition(2, 3) : SetupPosition(1, 2) }
    public static func testPosition(_ brand: RunSource) -> SetupPosition { brand.needsOwnApp ? SetupPosition(3, 3) : SetupPosition(2, 2) }

    /// Only a workout of the chosen source proves the path: what another app sends says nothing about this one.
    public static func proven(source: RunSource?, origins: [String]) -> [String] { origins.filter { source?.counts($0) ?? true } }

    public static func verdict(brand: RunSource?, origins: [String], read: TestRead?) -> WatchVerdict {
        let arrived = proven(source: brand, origins: origins)
        if !arrived.isEmpty { return .arrived(arrived) }
        guard let read else { return .reading }
        if read.workouts == 0 { return .nothing }
        let own = proven(source: brand, origins: read.apps)
        return own.isEmpty ? .otherApps(read.apps) : .seen(own)
    }

    /// Connecting again skips the watch's own steps only when we know which watch it is.
    public static func offerStage(reconnect: Bool, brand: RunSource?) -> SetupStage { reconnect && brand != nil ? .permissions : .brands }

    /// The connection is done: nothing left for the person to do.
    public static func done(_ verdict: WatchVerdict) -> Bool {
        switch verdict {
        case .arrived, .seen: return true
        default: return false
        }
    }
}
