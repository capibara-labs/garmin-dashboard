import Foundation

/// Which sources are in the tree, in order, and what the phone holds of each one. Twin of Android `SourceList.kt`.
public enum SourceList {
    /// The source an origin is, only when its app is known for sure.
    public static func detected(_ origin: String) -> RunSource? { RunSource.of(origin: origin) }

    /// The ones the server already got (newest first), then the ones added by hand (oldest first), then the ones only the
    /// phone knows of: with a run in the test read (`seen`, newest first) or uploaded from here. One that cannot connect here
    /// is never next to others; it shows alone when it is all there is and it is the `focused` one. One taken off the tree
    /// (`removed`, with when) stays out until a run newer than that is seen.
    public static func of(added: [RunSource], arrived: [RunSource: Date] = [:], seen: [RunSource: Date] = [:],
                          uploaded: [RunSource] = [], focused: RunSource? = nil, removed: [RunSource: Date] = [:]) -> [RunSource] {
        func back(_ source: RunSource) -> Bool {
            guard let at = removed[source] else { return true }
            return [arrived[source], seen[source]].compactMap { $0 }.contains { $0 > at }
        }
        func newestFirst(_ found: [RunSource: Date]) -> [RunSource] {
            found.sorted { $0.value == $1.value ? $0.key.rawValue < $1.key.rawValue : $0.value > $1.value }.map(\.key)
        }
        var list: [RunSource] = []
        for source in newestFirst(arrived) + added + newestFirst(seen) + uploaded
        where source.canConnect && back(source) && !list.contains(source) { list.append(source) }
        if list.isEmpty, let focused, !focused.canConnect { return [focused] }
        return list
    }

    /// An app nobody knows proves a watch only when it is the one watch of the tree.
    public static func onlyWatch(_ list: [RunSource]) -> Bool { list.filter { !$0.isPhoneApp }.count <= 1 }

    /// One `PhoneState` per source of the tree: `phone` carries what is true for all of them (one test read), the store what each
    /// one remembers. `answered` = the server spoke about that source in this visit.
    public static func states(store: PathStore, phone: PhoneState, answered: (RunSource) -> Bool = { _ in false }) -> [PhoneState] {
        var llegadas: [RunSource: Llegada] = [:]
        var arrived: [RunSource: Date] = [:]
        var removed: [RunSource: Date] = [:]
        for source in RunSource.allCases {
            llegadas[source] = store.llegada(source)
            removed[source] = store.removedAt(source)
            // An app nobody knows is no news of a source that was not added.
            if let there = llegadas[source], store.added.contains(source) || detected(there.app) == source { arrived[source] = there.endedAt }
        }
        var seen: [RunSource: Date] = [:]
        for (origin, run) in phone.read?.runs ?? [:] {
            if let source = detected(origin) { seen[source] = max(seen[source] ?? run.end, run.end) }
        }
        let list = of(added: store.added, arrived: arrived, seen: seen, uploaded: phone.runOrigins.compactMap(detected),
                      focused: store.source, removed: removed)
        let one = onlyWatch(list)
        return list.map { source in
            var s = phone
            s.source = source
            s.alone = source.isPhoneApp || one
            s.claimedAt = store.claimedAt(source)
            s.llegada = llegadas[source]
            s.serverAnswered = answered(source)
            s.ranAt = store.ranAt(source)
            s.ranNewest = store.ranNewest(source)
            return s
        }
    }

    public static func treeSource(_ state: PhoneState) -> TreeSource? {
        guard let source = state.source else { return nil }
        let minutes = PathGatherer.there(state).map { max(0, Int(state.now.timeIntervalSince($0.endedAt) / 60)) }
        return TreeSource(source, ConnectionPath.of(PathGatherer.facts(state)), minutes: minutes)
    }

    /// `datos.arbol` of the report.
    public static func codes(_ states: [PhoneState]) -> [String] {
        states.compactMap(treeSource).map { "\($0.source.rawValue):\($0.pathCase.rawValue)" }
    }

    /// Without a connection and with something that had arrived: one tap brings all of them back.
    public static func isPaused(_ states: [PhoneState]) -> Bool {
        states.contains { !$0.connected && PathGatherer.there($0) != nil }
    }
}
