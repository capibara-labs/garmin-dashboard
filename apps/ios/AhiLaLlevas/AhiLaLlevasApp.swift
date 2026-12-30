import SwiftUI
import GoogleSignIn
import AhiCore

@main
struct AhiLaLlevasApp: App {
    @UIApplicationDelegateAdaptor(PushAppDelegate.self) private var appDelegate
    @Environment(\.scenePhase) private var scenePhase

    init() { Sources.launch() }

    var body: some Scene {
        WindowGroup {
            #if DEBUG
            if let shot = PathShots.requested { PathShots.view(shot) } else { root }
            #else
            root
            #endif
        }
        .onChange(of: scenePhase) { _, phase in
            #if DEBUG
            if PathShots.requested != nil { return }
            #endif
            if phase == .active { Sources.onAppOpen(); PushManager.start() }
        }
    }

    private var root: some View {
        RootView()
            .updateGate()
            .onOpenURL { url in if !GIDSignIn.sharedInstance.handle(url) { PushManager.openLink(url) } }
            .onContinueUserActivity(NSUserActivityTypeBrowsingWeb) { activity in
                if let url = activity.webpageURL { PushManager.openLink(url) }
            }
    }
}
