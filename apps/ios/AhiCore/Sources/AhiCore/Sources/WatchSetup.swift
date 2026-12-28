import Foundation

/// The watches the «Connect your watch» screen explains on iPhone. The names and steps live in the string catalog (`watch.<brand>.*`).
public enum WatchBrand: String, CaseIterable, Sendable {
    case apple, garmin, fitbit, amazfit, polar, coros, suunto, samsung, other

    /// Pixel Watch and Galaxy Watch4 or later do not pair with an iPhone, and the older Samsung ones do not write to Apple Health.
    public var canConnect: Bool { self != .samsung }
    /// The watch's own app must write to Apple Health first (the Apple Watch already does).
    public var needsOwnApp: Bool { self != .apple }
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
}
