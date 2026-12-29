import Foundation

/// The name Sign in with Apple hands over (App Store guideline 4: never ask for it again). Blank parts are nil.
public struct AppleName: Equatable {
    public let given: String?
    public let family: String?

    public init(given: String? = nil, family: String? = nil) {
        self.given = Self.clean(given)
        self.family = Self.clean(family)
    }

    public var isEmpty: Bool { given == nil && family == nil }

    private static func clean(_ text: String?) -> String? {
        let trimmed = text?.trimmingCharacters(in: .whitespacesAndNewlines) ?? ""
        return trimmed.isEmpty ? nil : trimmed
    }
}

/// Apple gives the name only on the FIRST authorization: it waits on the phone, per Apple user, until there is a real session.
public struct PendingAppleNames {
    private let defaults: UserDefaults

    public init(defaults: UserDefaults = .standard) { self.defaults = defaults }

    /// The name to send now: what Apple just gave (kept for later), else what an earlier try without a session left.
    public func nameToSend(_ fresh: AppleName, user: String) -> AppleName {
        if !fresh.isEmpty {
            defaults.set(["given": fresh.given ?? "", "family": fresh.family ?? ""], forKey: key(user))
            return fresh
        }
        let stored = defaults.dictionary(forKey: key(user)) as? [String: String]
        return AppleName(given: stored?["given"], family: stored?["family"])
    }

    /// Forgets the name only when the server's answer is a session. «¿Es tu primera vez?» keeps it: backing out of that
    /// page creates nothing, and Apple will not give the name again (the server fills only empty names, resending is harmless).
    public func answered(_ result: ApiResult<EntryOutcome>, user: String) {
        if case .ok(.session) = result { defaults.removeObject(forKey: key(user)) }
    }

    private func key(_ user: String) -> String { "apple.pendingName." + user }
}
