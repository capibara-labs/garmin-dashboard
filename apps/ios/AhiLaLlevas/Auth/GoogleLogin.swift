import UIKit
import GoogleSignIn
import AhiCore

enum GoogleOutcome { case token(String), ended(SignInProblem) }

/// Google Sign-In. The iOS client ID signs in; `serverClientID` (the web client the server verifies) becomes the
/// ID token's audience, so the server needs no change (same as Android's `serverClientId`).
enum GoogleLogin {
    private static func plist(_ key: String) -> String {
        (Bundle.main.object(forInfoDictionaryKey: key) as? String)?.trimmingCharacters(in: .whitespaces) ?? ""
    }

    static var iosClientID: String { plist("GIDClientID") }
    static var webClientID: String { plist("GIDServerClientID") }
    /// The button is hidden until Pedro puts the iOS client ID in `project.yml`.
    static var isAvailable: Bool { !iosClientID.isEmpty && !webClientID.isEmpty }

    @MainActor
    static func requestToken(nonce: String) async -> GoogleOutcome {
        guard isAvailable, let presenter = topController() else { return .ended(SignInProblem(cause: "no_presenter")) }
        GIDSignIn.sharedInstance.configuration = GIDConfiguration(clientID: iosClientID, serverClientID: webClientID)
        do {
            let result = try await GIDSignIn.sharedInstance.signIn(withPresenting: presenter, hint: nil,
                                                                  additionalScopes: nil, nonce: nonce)
            if let token = result.user.idToken?.tokenString { return .token(token) }
            return .ended(SignInProblem(cause: "no_token"))
        } catch let error as NSError {
            let cancelled = error.code == GIDSignInError.canceled.rawValue
            return .ended(.google(code: error.code, cancelled: cancelled).wrapping(error))
        }
    }

    @MainActor
    private static func topController() -> UIViewController? {
        let scene = UIApplication.shared.connectedScenes.compactMap { $0 as? UIWindowScene }.first
        var top = scene?.keyWindow?.rootViewController
        while let next = top?.presentedViewController { top = next }
        return top
    }
}
