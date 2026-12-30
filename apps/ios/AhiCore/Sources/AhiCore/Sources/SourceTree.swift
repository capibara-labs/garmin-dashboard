import Foundation

/*
 * Several sources at once, drawn as a tree (docs/PLAN_ARBOL.md). `ConnectionPath` still judges one source; here is which sources
 * there are and what the drawing of all of them shows. Twin of Android `SourceTree.kt`.
 */

/// The word under a source.
public enum SourceWord: String, CaseIterable, Sendable {
    case connected, onTheWay = "on_the_way", looking, paused, toConnect = "to_connect", stuck, arrives, old, cut, run
}

/// One source with its path; `minutes` = age of its newest arrived run (nil = none).
public struct TreeSource: Equatable, Sendable {
    public var source: RunSource
    public var pathCase: PathCase
    public var first: LinkLook
    public var second: LinkLook
    public var minutes: Int?

    public init(source: RunSource, pathCase: PathCase, first: LinkLook, second: LinkLook, minutes: Int? = nil) {
        self.source = source; self.pathCase = pathCase; self.first = first; self.second = second; self.minutes = minutes
    }

    public init(_ source: RunSource, _ path: ConnectionPath, minutes: Int? = nil) {
        self.init(source: source, pathCase: path.pathCase, first: path.first, second: path.second, minutes: minutes)
    }

    /// Its runs get to the server as far as anyone knows: a run stuck on the way is not good.
    public var isGood: Bool { (first == .ok || first == .live) && second != .broken }

    public var word: SourceWord {
        let proven = first == .ok || first == .live
        switch pathCase {
        // Grey: it may be disconnected or just not used.
        case .old: return .old
        case .ready: return .connected
        case .onTheWay: return .onTheWay
        case .checking: return .looking
        // It arrived before: signing out or disconnecting stopped the reading for all of them.
        case .step2 where minutes != nil: return .paused
        case .step1, .step2, .connectFailed, .permissionDenied, .permissionDistance, .healthUnsupported, .healthMissing, .connectHealth, .choose:
            return .toConnect
        default:
            if proven && second == .broken { return .stuck }
            if proven { return .arrives }
            return first == .broken ? .cut : .run
        }
    }
}

/// What the drawing shows of the sources; the table is apps/shared/connection_tree.json.
public struct SourceTree: Equatable, Sendable {
    static let maxShown = 3
    /// The codes of the tree a report carries.
    static let maxReported = 15

    /// The sources drawn; `more` are behind «+N».
    public let visible: [RunSource]
    public let more: Int
    /// Some hidden one is not good.
    public let hiddenPending: Bool
    /// Apple Health -> Ahí la Llevas, one for all.
    public let trunk: LinkLook
    public let words: [RunSource: SourceWord]

    /// `sources` in the order of the tree; `focused` is one of them (else the first one counts as focused).
    public static func of(_ sources: [TreeSource], focused: RunSource?) -> SourceTree {
        let ids = sources.map(\.source)
        let pending = sources.filter { !$0.isGood && $0.pathCase != .old }.map(\.source)
        let chosen = sources.first { $0.source == focused } ?? sources.first
        var visible = ids
        if ids.count > maxShown, let chosen {
            var other = chosen.source
            if other == ids[0] { other = pending.first { $0 != ids[0] } ?? ids[1] }
            visible = [ids[0], other]
        }
        var trunk = chosen?.second ?? .off
        if trunk == .off || trunk == .assumed {
            if sources.contains(where: { $0.second == .live }) { trunk = .live }
            else if sources.contains(where: { $0.second == .ok }) { trunk = .ok }
        }
        return SourceTree(visible: visible, more: ids.count - visible.count, hiddenPending: pending.contains { !visible.contains($0) },
                          trunk: trunk, words: Dictionary(uniqueKeysWithValues: sources.map { ($0.source, $0.word) }))
    }
}
