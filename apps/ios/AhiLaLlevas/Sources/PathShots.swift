#if DEBUG
import SwiftUI
import AhiCore

/// Debug only: the connect screen in a fixed state, to look at it (`-AHI_PATH_SHOT <name>`, with `-AHI_PATH_THEME dark` and
/// `-AHI_PATH_BOTTOM YES` for the end of the page). Release has none of it. The cases are those of
/// docs/muestras/conectar/arbol.html, with Apple Health in the middle.
@MainActor
enum PathShots {
    static var requested: String? { UserDefaults.standard.string(forKey: "AHI_PATH_SHOT") }

    static func view(_ name: String) -> some View {
        AppSettings.shared.setLanguage("es")
        AppSettings.shared.setTheme(UserDefaults.standard.string(forKey: "AHI_PATH_THEME") ?? "light")
        let model = ConnectViewModel(offer: name == "first")
        let shot = shot(name)
        var phone = PhoneState(source: nil, now: Date())
        let apart = ["first", "searching", "nothing", "denied"]
        if apart.contains(name) {
            phone.asked = name == "first" ? [] : [.workouts]
            phone.connected = name != "first"
            phone.read = name == "searching" ? nil : TestRead()
        } else if var first = shot.states.first {
            first.source = nil
            phone = first
        }
        model.freeze(shot.states, phone: phone, focus: shot.focus, asking: name == "question_more", all: name == "list",
                     looking: name == "looking" ? .adidas : nil, searching: name == "searching", found: name == "found")
        return ConnectView(model: model, bottom: UserDefaults.standard.bool(forKey: "AHI_PATH_BOTTOM"))
    }

    /// What a source has in a shot.
    private enum Has { case arrives, old, todo, waiting, seen, bad, duplicate, stuck }

    private static func shot(_ name: String) -> (states: [PhoneState], focus: RunSource?) {
        let both: [(RunSource, Has)] = [(.garmin, .arrives), (.adidas, .arrives)]
        let adidas: (Has) -> [(RunSource, Has)] = { [(.garmin, .arrives), (.adidas, $0)] }
        switch name {
        case "question_more": return (states([(.garmin, .arrives)]), .garmin)
        case "found": return (states(both + [(.strava, .old)], connected: true), .garmin)
        case "only": return (states([(.garmin, .arrives)]), .garmin)
        case "add", "looking": return (states(adidas(.todo)), .adidas)
        case "waiting": return (states(adidas(.waiting)), .adidas)
        case "unconfirmed": return (states([(.adidas, .waiting)], reads: false), .adidas)
        case "seen": return (states(adidas(.seen)), .adidas)
        case "arrived": return (states(both), .adidas)
        case "bad": return (states(adidas(.bad)), .adidas)
        case "old": return (states([(.garmin, .old), (.adidas, .waiting)]), .garmin)
        case "duplicate": return (states(adidas(.duplicate)), .adidas)
        case "stuck": return (states(adidas(.stuck), server: .down), .adidas)
        case "three": return (states(both + [(.strava, .waiting)]), .strava)
        case "five", "list":
            return (states(both + [(.strava, .waiting), (.fitbit, .arrives), (.polar, .arrives)]), .strava)
        case "paused": return (states(both + [(.strava, .todo)], connected: false), .garmin)
        case "step1": return (states([(.strava, .todo)], connected: false, claimed: false), .strava)
        case "step2": return (states([(.apple, .todo)], connected: false), .apple)
        case "samsung": return (states([(.samsung, .todo)], connected: false), .samsung)
        default: return ([], nil)
        }
    }

    private static func states(_ sources: [(RunSource, Has)], connected: Bool = true, claimed: Bool? = nil,
                               server: PathServer? = nil, reads: Bool = true) -> [PhoneState] {
        let now = Date()
        let origins: [RunSource: String] = [.garmin: "com.garmin.connect.mobile", .adidas: "com.runtastic.Runtastic",
                                            .strava: "com.strava.stravaride", .fitbit: "com.fitbit.FitbitMobile",
                                            .polar: "fi.polar.flow"]
        let km: [RunSource: Double] = [.garmin: 8.2, .adidas: 5.04, .strava: 6.1, .fitbit: 4.5, .polar: 3]
        var read = TestRead(workouts: reads ? 1 : 0)
        var arrived: [RunSource: Llegada] = [:]
        for (source, has) in sources {
            guard let origin = origins[source] else { continue }
            let days: Double = has == .old ? 95 : has == .seen ? 4 : 0
            let end = now.addingTimeInterval(-days * 86400 - (has == .stuck ? 5400 : 1200))
            if [.arrives, .old, .seen, .duplicate, .stuck].contains(has) && reads {
                read.runs[origin] = RunSeen(end: end, meters: km[source]! * 1000, seconds: 2476)
            }
            // A paused one had arrived before signing out; a stuck one is newer than what the server has.
            if [.arrives, .old, .duplicate].contains(has) || (!connected && has == .arrives) {
                arrived[source] = Llegada(app: origin, km: km[source]!, durationS: 2476, endedAt: end, counts: has != .duplicate,
                                          reason: has == .duplicate ? "duplicada" : nil)
            }
        }
        return sources.map { source, has in
            var s = PhoneState(source: source, now: now)
            s.alone = sources.filter { !$0.0.isPhoneApp }.count < 2
            s.claimedAt = claimed ?? (has != .todo || source == .apple) ? now : nil
            s.asked = connected ? [.workouts] : []
            s.connected = connected
            // The «seen» one was connected after its newest run.
            s.connectedAt = connected ? now.addingTimeInterval(has == .seen ? -86400 : -100 * 86400) : nil
            s.read = read
            s.llegada = arrived[source]
            s.serverAnswered = true
            s.server = server
            if has == .bad { s.ranAt = now }
            return s
        }
    }
}
#endif
