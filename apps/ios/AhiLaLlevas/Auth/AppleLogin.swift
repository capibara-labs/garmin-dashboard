import SwiftUI
import UIKit
import AuthenticationServices
import AhiCore

/// What Apple answered: the identity token, the Apple user and the name (only there on the first authorization). Never log it.
struct AppleCredential { let token: String; let user: String; let name: AppleName }

enum AppleOutcome { case credential(AppleCredential), ended(SignInProblem) }

/// Sign in with Apple. The caller passes the SHA-256 (hex) of the server's nonce; Apple copies it into the identity
/// token and the server compares it (`AppAPI.sha256Hex`, web/apple.py).
@MainActor
final class AppleLogin: NSObject, ASAuthorizationControllerDelegate, ASAuthorizationControllerPresentationContextProviding {
    private var continuation: CheckedContinuation<AppleOutcome, Never>?
    private var controller: ASAuthorizationController?
    /// Keeps the instance alive while the Apple sheet is up.
    private static var current: AppleLogin?

    static func requestToken(hashedNonce: String) async -> AppleOutcome {
        let login = AppleLogin()
        current = login
        defer { current = nil }
        return await login.run(hashedNonce: hashedNonce)
    }

    private func run(hashedNonce: String) async -> AppleOutcome {
        await withCheckedContinuation { (c: CheckedContinuation<AppleOutcome, Never>) in
            continuation = c
            let request = ASAuthorizationAppleIDProvider().createRequest()
            request.requestedScopes = [.fullName, .email]
            request.nonce = hashedNonce
            let controller = ASAuthorizationController(authorizationRequests: [request])
            controller.delegate = self
            controller.presentationContextProvider = self
            self.controller = controller
            controller.performRequests()
        }
    }

    private func finish(_ outcome: AppleOutcome) {
        continuation?.resume(returning: outcome)
        continuation = nil
        controller = nil
    }

    func authorizationController(controller: ASAuthorizationController, didCompleteWithAuthorization authorization: ASAuthorization) {
        if let credential = authorization.credential as? ASAuthorizationAppleIDCredential,
           let data = credential.identityToken, let token = String(data: data, encoding: .utf8), !token.isEmpty {
            let name = AppleName(given: credential.fullName?.givenName, family: credential.fullName?.familyName)
            finish(.credential(AppleCredential(token: token, user: credential.user, name: name)))
        } else {
            finish(.ended(SignInProblem(cause: "no_token")))
        }
    }

    func authorizationController(controller: ASAuthorizationController, didCompleteWithError error: Error) {
        let e = error as NSError
        finish(.ended(.apple(domain: e.domain, code: e.code).wrapping(e)))
    }

    func presentationAnchor(for controller: ASAuthorizationController) -> ASPresentationAnchor {
        let scene = UIApplication.shared.connectedScenes.compactMap { $0 as? UIWindowScene }.first
        return scene?.keyWindow ?? ASPresentationAnchor()
    }
}

/// The system «Continue with Apple» button (black on light, white on dark), 52 pt tall with the app's pill shape.
struct AppleButton: UIViewRepresentable {
    let dark: Bool
    let enabled: Bool
    let action: () -> Void

    func makeUIView(context: Context) -> ASAuthorizationAppleIDButton {
        let b = ASAuthorizationAppleIDButton(authorizationButtonType: .continue,
                                             authorizationButtonStyle: dark ? .white : .black)
        b.cornerRadius = 26
        b.addTarget(context.coordinator, action: #selector(Coordinator.tapped), for: .touchUpInside)
        b.accessibilityIdentifier = "entry.apple"
        return b
    }

    func updateUIView(_ b: ASAuthorizationAppleIDButton, context: Context) {
        context.coordinator.action = action
        b.isEnabled = enabled
        b.alpha = enabled ? 1 : 0.5
    }

    func makeCoordinator() -> Coordinator { Coordinator(action) }

    final class Coordinator: NSObject {
        var action: () -> Void
        init(_ action: @escaping () -> Void) { self.action = action }
        @objc func tapped() { action() }
    }
}
