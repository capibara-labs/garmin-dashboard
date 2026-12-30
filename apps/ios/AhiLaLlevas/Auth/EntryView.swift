import SwiftUI
import OSLog
import SafariServices
import AhiCore

private let entryLog = Logger(subsystem: "com.ahilallevas.app", category: "check")

/// Native entry screen: Apple, Google or email -> code (port of Android `Entrada`).
struct EntryView: View {
    @ObservedObject private var settings = AppSettings.shared
    @State private var state = EntryState()
    @State private var resendingFlag = false
    /// The sign-in would create an account: the site's «¿Es tu primera vez?» page, shown over this screen until it ends.
    @State private var questionURL: URL?
    @State private var questionCookie: RegistrationCookie?
    @State private var legalPage: LegalPage?
    @FocusState private var focus: Bool
    @Environment(\.colorScheme) private var colorScheme
    private let api = AppAPI(base: AppConfig.baseURL, transport: URLSessionTransport(
        userAgent: AppURLs.applicationName(version: AppConfig.version, build: AppConfig.build)), mark: PhoneMark.value)

    private var p: UIPalette { UIPalette(settings.palette) }
    private func tr(_ key: String) -> String { settings.tr(key) }

    var body: some View {
        ZStack {
            p.background.ignoresSafeArea()
            ScrollView {
                VStack(spacing: 0) {
                    Logo().frame(width: 88, height: 88).padding(.top, 32)
                    Text("Ahí la Llevas").font(.system(size: 28, weight: .bold)).foregroundStyle(p.ink).padding(.top, 12)
                        .accessibilityIdentifier("entry.title")
                    Spacer().frame(height: 32)
                    switch state.step {
                    case .start: start
                    case .email: emailStep
                    case .code: codeStep
                    }
                    if let f = state.failure {
                        Text(message(f)).font(.system(size: 14)).foregroundStyle(p.error)
                            .multilineTextAlignment(.center).padding(.top, 12)
                            .accessibilityIdentifier("entry.error.\(String(describing: f))")
                    }
                    // On every step, so anyone can say which build they have before signing in.
                    Text(String(format: tr("entry.version"), "\(AppConfig.version) (\(AppConfig.build ?? "0"))"))
                        .font(.system(size: 13)).foregroundStyle(p.ink2).padding(.top, 16)
                        .accessibilityIdentifier("entry.version")
                    Spacer().frame(height: 16)
                }
                .padding(.horizontal, 28)
                .frame(maxWidth: .infinity)
            }
            .scrollBounceBehavior(.basedOnSize)
            .accessibilityIdentifier("entry.screen")
        }
        .preferredColorScheme(settings.colorScheme)
        .fullScreenCover(isPresented: Binding(get: { questionURL != nil }, set: { if !$0 { questionURL = nil } })) {
            if let url = questionURL {
                NewAccountView(url: url, cookie: questionCookie, api: api, palette: p, backTitle: tr("entry.back")) { questionURL = nil }
            }
        }
        .sheet(item: $legalPage) { SafariPage(url: $0.url).ignoresSafeArea() }
        .onChange(of: state) { log($0) }
        .onChange(of: state.termsMissing) { missing in
            if missing { UIAccessibility.post(notification: .announcement, argument: tr("entry.terms.missing")) }
        }
        .onAppear { log(state); autoDriveForSelfCheck() }
    }

    // MARK: steps

    @ViewBuilder private var start: some View {
        terms
        Spacer().frame(height: 8)
        // Always laid out (only its opacity changes), so asking for the tick never moves anything.
        Text(tr("entry.terms.missing")).font(.footnote).foregroundStyle(p.error).multilineTextAlignment(.center)
            .fixedSize(horizontal: false, vertical: true)
            .opacity(state.termsMissing ? 1 : 0).accessibilityHidden(!state.termsMissing)
            .accessibilityIdentifier("entry.terms.missing")
        Spacer().frame(height: 8)
        // Apple is always shown, first, with the same size as the other options (App Store guideline 4.8).
        AppleButton(dark: colorScheme == .dark, enabled: !state.busy) { signInWithApple() }
            .frame(maxWidth: .infinity, minHeight: 52, maxHeight: 52)
            .overlay { if state.busy { ProgressView().tint(p.ink2) } }
        Spacer().frame(height: 12)
        if GoogleLogin.isAvailable {
            filled("entry.google", id: "entry.google") { signInWithGoogle() }
            Spacer().frame(height: 12)
            bordered("entry.email", id: "entry.email") { state.showEmail() }
        } else {
            filled("entry.email", id: "entry.email") { state.showEmail() }
        }
    }

    /// The terms (App Store guideline 1.2): the box, the two public pages and the zero-tolerance line.
    private var terms: some View {
        VStack(spacing: 4) {
            Button { state.toggleTerms() } label: {
                HStack(alignment: .top, spacing: 12) {
                    Image(systemName: state.termsAccepted ? "checkmark.square.fill" : "square")
                        .font(.title2).foregroundStyle(state.termsAccepted ? p.accent : p.ink2)
                    Text(tr("entry.terms.accept")).font(.subheadline).foregroundStyle(p.ink)
                        .multilineTextAlignment(.leading).fixedSize(horizontal: false, vertical: true)
                        .frame(maxWidth: .infinity, alignment: .leading)
                }
                .frame(minHeight: 44)
                .contentShape(Rectangle())
            }
            .buttonStyle(.plain)
            .disabled(state.busy)
            .accessibilityLabel(tr("entry.terms.accept"))
            .accessibilityValue(tr(state.termsAccepted ? "entry.terms.ticked" : "entry.terms.unticked"))
            .accessibilityAddTraits(state.termsAccepted ? [.isButton, .isSelected] : .isButton)
            .accessibilityIdentifier("entry.terms")
            ViewThatFits(in: .horizontal) {
                HStack(spacing: 24) { legalLinks }
                VStack(spacing: 0) { legalLinks }
            }
            Text(tr("entry.terms.zero_tolerance")).font(.footnote).foregroundStyle(p.ink2)
                .multilineTextAlignment(.center).fixedSize(horizontal: false, vertical: true)
        }
    }

    @ViewBuilder private var legalLinks: some View {
        legalLink("entry.terms.rules", path: "/reglas")
        legalLink("entry.terms.privacy", path: "/privacidad")
    }

    /// The key of the text is also the accessibility identifier.
    private func legalLink(_ key: String, path: String) -> some View {
        Button {
            let base = AppConfig.baseURL.hasSuffix("/") ? String(AppConfig.baseURL.dropLast()) : AppConfig.baseURL
            legalPage = URL(string: base + path).map(LegalPage.init)
        } label: {
            Text(tr(key)).font(.subheadline).underline().frame(minWidth: 44, minHeight: 44).contentShape(Rectangle())
        }
        .foregroundStyle(p.accent)
        .accessibilityAddTraits(.isLink)
        .accessibilityIdentifier(key)
    }

    @ViewBuilder private var emailStep: some View {
        heading("entry.email.title")
        Spacer().frame(height: 16)
        field(text: Binding(get: { state.email }, set: { state.setEmail($0) }), label: "entry.email.field",
              keyboard: .emailAddress, center: false, id: "entry.email.field")
        Spacer().frame(height: 16)
        filled("entry.send_code", id: "entry.send_code") { askCode(resend: false) }
        plain("entry.back", color: p.ink2, id: "entry.back") { state.back() }
    }

    @ViewBuilder private var codeStep: some View {
        heading("entry.code.title")
        Text(String(format: tr("entry.code.notice"), state.trimmedEmail)).font(.system(size: 14))
            .foregroundStyle(p.ink2).multilineTextAlignment(.center).padding(.top, 8)
            .accessibilityIdentifier("entry.code.notice")
        Spacer().frame(height: 16)
        field(text: Binding(get: { state.code }, set: { state.setCode($0) }), label: "entry.code.field",
              keyboard: .numberPad, center: true, id: "entry.code.field")
        Spacer().frame(height: 16)
        filled("entry.enter", id: "entry.enter") { enter() }
        resendButton
        plain("entry.change_email", color: p.ink2, id: "entry.change_email") { state.changeEmail() }
    }

    /// «Reenviar código»: same spinner as the other buttons while the request runs (same size, no layout jump); the
    /// offline / timeout / server messages come from the shared failure line under the form.
    private var resendButton: some View {
        Button { askCode(resend: true) } label: {
            ZStack {
                Text(tr(state.resent ? "entry.resent" : "entry.resend")).opacity(resending ? 0 : 1)
                if resending { ProgressView().tint(p.ink2).accessibilityIdentifier("entry.resend.busy") }
            }
            .frame(minHeight: 44)
        }
        .foregroundStyle(p.accent)
        .disabled(state.busy)
        .accessibilityIdentifier("entry.resend")
    }

    private var resending: Bool { resendingFlag && state.busy }

    // MARK: actions

    private func askCode(resend: Bool) {
        guard state.emailIsAskable(), state.begin() else { return }
        let email = state.trimmedEmail
        resendingFlag = resend
        Task {
            let r = await api.requestCode(email: email, language: settings.language)
            resendingFlag = false
            send(state.trackEmail(r, app: AppConfig.version))
            state.codeRequested(r, fromCodeStep: resend)
        }
    }

    private func enter() {
        guard state.codeIsComplete(), state.begin() else { return }
        let (email, code) = (state.trimmedEmail, state.code)
        Task {
            let r = await api.enter(email: email, code: code, termsAccepted: state.termsAccepted)
            send(state.trackEmail(r, app: AppConfig.version))
            handle(state.signedIn(r, bad: .code))
        }
    }

    private func signInWithGoogle() {
        guard state.begin() else { return }
        Task {
            switch await api.nonce() {
            case .ok(let nonce):
                switch await GoogleLogin.requestToken(nonce: nonce) {
                case .token(let t):
                    let r = await api.google(idToken: t, nonce: nonce, termsAccepted: state.termsAccepted)
                    send(state.track(.google, step: .server, r, app: AppConfig.version))
                    handle(state.signedIn(r, bad: .google))
                case .ended(let problem):
                    send(state.providerEnded(.google, problem, app: AppConfig.version))
                }
            case let r:
                send(state.track(.google, step: .nonce, r, app: AppConfig.version))
                state.failed(r, bad: .google)
            }
        }
    }

    private func signInWithApple() {
        guard state.begin() else { return }
        Task {
            switch await api.nonce() {
            case .ok(let nonce):
                switch await AppleLogin.requestToken(hashedNonce: AppAPI.sha256Hex(nonce)) {
                case .credential(let c):
                    let pending = PendingAppleNames()
                    let name = pending.nameToSend(c.name, user: c.user)
                    let r = await api.apple(identityToken: c.token, nonce: nonce, name: name, termsAccepted: state.termsAccepted)
                    pending.answered(r, user: c.user)
                    send(state.track(.apple, step: .server, r, app: AppConfig.version))
                    handle(state.signedIn(r, bad: .apple))
                case .ended(let problem):
                    send(state.providerEnded(.apple, problem, app: AppConfig.version))
                }
            case let r:
                send(state.track(.apple, step: .nonce, r, app: AppConfig.version))
                state.failed(r, bad: .apple)
            }
        }
    }

    /// Fire and forget: never blocks or changes the screen.
    private func send(_ report: SignInReport?) {
        guard var report else { return }
        report.system = UIDevice.current.systemVersion
        let api = api
        Task { [report] in await api.reportFailure(report) }
    }

    /// A session signs in; «would create an account» opens the question page (nothing is created before the person answers).
    private func handle(_ outcome: EntryOutcome?) {
        switch outcome {
        case .session(let s): AppModel.shared.signIn(s)
        case .newAccount(let path, let cookie):
            questionCookie = cookie
            questionURL = NewAccountHandoff.questionURL(path: path, base: AppConfig.baseURL)
        case nil: break
        }
    }

    private func message(_ f: EntryFailure) -> String {
        switch f {
        case .offline: return tr("entry.error.offline")
        case .timeout: return tr("entry.error.timeout")
        case .server: return tr("entry.error.server")
        case .code: return tr("entry.error.code")
        case .limit: return tr("entry.error.limit")
        case .email: return tr("entry.error.email")
        case .google: return tr("entry.error.google")
        case .apple: return tr("entry.error.apple")
        case .googleCancelled: return tr("entry.error.google_cancelled")
        case .appleUnknown: return tr("entry.error.apple_unknown")
        case .appleCancelled: return tr("entry.error.apple_cancelled")
        }
    }

    // MARK: debug self-check

    private func log(_ s: EntryState) {
        guard AppConfig.selfCheck else { return }
        entryLog.notice("selfcheck entry step=\(String(describing: s.step), privacy: .public) failure=\(String(describing: s.failure), privacy: .public) busy=\(s.busy) google=\(GoogleLogin.isAvailable) email=\(s.trimmedEmail, privacy: .public)")
    }

    /// DEBUG: `-AHI_AUTO_EMAIL a@b.test` types the email and asks for the code, to check the flow without a UI test.
    private func autoDriveForSelfCheck() {
        #if DEBUG
        let args = CommandLine.arguments
        guard AppConfig.selfCheck, let i = args.firstIndex(of: "-AHI_AUTO_EMAIL"), i + 1 < args.count, state.step == .start else { return }
        state.toggleTerms(); state.showEmail(); state.setEmail(args[i + 1]); askCode(resend: false)
        #endif
    }

    // MARK: pieces

    private func heading(_ key: String) -> some View {
        Text(tr(key)).font(.system(size: 20, weight: .semibold)).foregroundStyle(p.ink)
    }

    private func filled(_ key: String, id: String, action: @escaping () -> Void) -> some View {
        Button(action: action) {
            ZStack {
                Text(tr(key)).font(.system(size: 16, weight: .semibold)).opacity(state.busy ? 0 : 1)
                if state.busy { ProgressView().tint(p.ink2).accessibilityIdentifier("entry.busy") }
            }
            .frame(maxWidth: .infinity, minHeight: 52)
        }
        .buttonStyle(.plain)
        .foregroundStyle(state.busy ? p.ink2 : p.onAccent)
        .background(state.busy ? p.surface : p.accent, in: RoundedRectangle(cornerRadius: 26))
        .disabled(state.busy)
        .accessibilityIdentifier(id)
    }

    private func bordered(_ key: String, id: String, action: @escaping () -> Void) -> some View {
        Button(action: action) {
            Text(tr(key)).font(.system(size: 16)).frame(maxWidth: .infinity, minHeight: 52)
        }
        .buttonStyle(.plain)
        .foregroundStyle(p.ink)
        .overlay(RoundedRectangle(cornerRadius: 26).stroke(p.ink2, lineWidth: 1))
        .disabled(state.busy)
        .accessibilityIdentifier(id)
    }

    private func plain(_ key: String, color: Color, id: String, action: @escaping () -> Void) -> some View {
        Button(tr(key), action: action).foregroundStyle(color).frame(minHeight: 44).accessibilityIdentifier(id)
    }

    private func field(text: Binding<String>, label: String, keyboard: UIKeyboardType, center: Bool, id: String) -> some View {
        TextField("", text: text, prompt: Text(tr(label)).foregroundStyle(p.ink2))
            .keyboardType(keyboard)
            .textContentType(keyboard == .emailAddress ? .emailAddress : .oneTimeCode)
            .textInputAutocapitalization(.never).autocorrectionDisabled()
            .multilineTextAlignment(center ? .center : .leading)
            .font(.system(size: 20)).tracking(center ? 6 : 0)
            .foregroundStyle(p.ink).tint(p.accent)
            .focused($focus)
            .padding(.horizontal, 14).frame(minHeight: 56)
            .background(p.surface, in: RoundedRectangle(cornerRadius: 4))
            .overlay(RoundedRectangle(cornerRadius: 4).stroke(focus ? p.accent : p.ink2, lineWidth: 1))
            .accessibilityLabel(tr(label))
            .accessibilityIdentifier(id)
    }
}

private struct LegalPage: Identifiable {
    let url: URL
    var id: URL { url }
}

/// A public page of the site in the in-app Safari sheet.
private struct SafariPage: UIViewControllerRepresentable {
    let url: URL
    func makeUIViewController(context: Context) -> SFSafariViewController { SFSafariViewController(url: url) }
    func updateUIViewController(_ controller: SFSafariViewController, context: Context) {}
}

/// The brand mark: the loose monito (`BrandMark`, scripts/iconos_pwa.py) straight on the page colour; its navy outline reads
/// on the light and the dark page alike. Same figure as the web's header, not a hand-drawn copy.
private struct Logo: View {
    var body: some View {
        Image("BrandMark").resizable().scaledToFit().accessibilityHidden(true)
    }
}
