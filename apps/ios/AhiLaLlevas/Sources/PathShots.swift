#if DEBUG
import SwiftUI
import AhiCore

/// Debug only: the connect screen in a fixed state, to look at it (`-AHI_PATH_SHOT <name>`, with `-AHI_PATH_THEME dark` and
/// `-AHI_PATH_BOTTOM YES` for the end of the page). Release has none of it.
@MainActor
enum PathShots {
    static var requested: String? { UserDefaults.standard.string(forKey: "AHI_PATH_SHOT") }

    static func view(_ name: String) -> some View {
        AppSettings.shared.setLanguage("es")
        AppSettings.shared.setTheme(UserDefaults.standard.string(forKey: "AHI_PATH_THEME") ?? "light")
        let model = ConnectViewModel(offer: false)
        model.freeze(state(name), asking: name == "question")
        return ConnectView(model: model, bottom: UserDefaults.standard.bool(forKey: "AHI_PATH_BOTTOM"))
    }

    private static func state(_ name: String) -> PhoneState {
        let now = Date()
        let strava = "com.strava.stravaride"
        var s = PhoneState(source: .strava, now: now)
        func connected(_ read: TestRead = TestRead()) {
            s.claimedAt = now
            s.asked = [.workouts]
            s.connected = true
            s.connectedAt = now.addingTimeInterval(-86400)
            s.read = read
        }
        func run(_ origin: String, minutesAgo: Double) -> TestRead {
            var read = TestRead(workouts: 1, apps: [origin])
            read.runs[origin] = RunSeen(end: now.addingTimeInterval(-minutesAgo * 60), meters: 5040, seconds: 2476)
            return read
        }
        switch name {
        case "question": s.source = nil
        case "step1": break
        case "step2": s.source = .apple
        case "waiting": connected()
        case "ran":
            connected()
            s.ranAt = now
        case "arrived":
            connected(run(strava, minutesAgo: 20))
            s.llegada = Llegada(app: strava, km: 5.04, durationS: 2476, endedAt: now.addingTimeInterval(-1200), counts: true)
        case "other": connected(run("com.garmin.connect.mobile", minutesAgo: 60))
        case "server":
            connected(run(strava, minutesAgo: 8))
            s.server = .down
        case "samsung": s.source = .samsung
        default: break
        }
        return s
    }
}
#endif
