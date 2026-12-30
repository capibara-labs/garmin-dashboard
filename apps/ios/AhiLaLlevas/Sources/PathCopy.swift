import Foundation
import AhiCore

/// What each case says, as catalog keys (twin of Android `PathTexts`). The arguments of all of them are the chosen app or
/// watch (`%1$@`) and the other app seen (`%2$@`).
struct PathCopy {
    struct Link {
        let head: String
        let body: String
        init(_ head: String, _ body: String) { self.head = "path.\(head)"; self.body = "path.\(body)" }
    }

    let title: String
    let lead: String
    let first: Link
    let second: Link

    private init(_ title: String, _ lead: String, _ first: Link, _ second: Link) {
        self.title = "path.\(title)"; self.lead = "path.\(lead)"; self.first = first; self.second = second
    }

    private static let step1 = Link("h_step1", "b_step1")
    private static let step2 = Link("h_step2", "b_step2")
    private static let unchecked = Link("h_unchecked", "b_when_permitted")
    private static let canRead = Link("h_ok", "b_can_read")
    private static let sawRun = Link("h_ok", "b_saw_runs")
    private static let thisSide = Link("h_ok", "b_this_side")
    private static let looking = Link("h_unproven", "b_looking")

    /// `reason` is only used when a run arrived and does not count.
    static func of(_ path: ConnectionPath, source: RunSource, reason: String? = nil) -> PathCopy {
        // An Apple Watch has nothing to turn on: its first link says so.
        let automatic = source == .apple
        let should = Link(automatic ? "h_auto" : "h_should", "b_next_run")
        switch path.pathCase {
        case .choose:
            return PathCopy("q_title", "q_text", step1, step2)
        case .incompatible:
            return PathCopy("incompatible_t", "incompatible_l", Link("h_cut", "incompatible_a"), Link("h_cant", "incompatible_b"))
        case .healthUnsupported, .healthMissing:   // Apple Health is never «missing»: it is there or the device has none
            return PathCopy("unsupported_t", "unsupported_l", Link("h_step1", "unsupported_a"), Link("h_cut", "unsupported_b"))
        case .appMissing:
            return PathCopy("app_missing_t", "app_missing_l", Link("h_stops", "app_missing_a"), path.second == .ok ? canRead : step2)
        case .step1:
            return PathCopy("step1_t", "step1_l", step1, step2)
        case .step2:
            if automatic { return PathCopy("step2_auto_t", "step2_auto_l", Link("h_auto", "b_auto"), Link("h_only", "b_step2")) }
            return PathCopy("step2_t", "step2_l", Link("h_unchecked", "b_later"), step2)
        case .connectFailed:
            return PathCopy("connect_failed_t", "connect_failed_l", unchecked, Link("h_stops", "connect_failed_b"))
        case .permissionDenied:
            return PathCopy("denied_t", "denied_l", unchecked, Link("h_stops", "denied_b"))
        case .permissionDistance:
            return PathCopy("no_distance_t", "no_distance_l", unchecked, Link("h_stops", "no_distance_b"))
        case .account:
            return PathCopy("account_t", "account_l", path.first == .assumed ? Link("h_unproven", "b_when_permitted") : sawRun,
                            Link("h_stops", "account_b"))
        case .checking:
            return PathCopy("checking_t", "checking_l", looking, looking)
        case .runWithoutDistance:
            return PathCopy("run_no_distance_t", "run_no_distance_l", Link("h_nodistance", "run_no_distance_a"), thisSide)
        case .onTheWay:
            return PathCopy("on_the_way_t", "on_the_way_l", sawRun, Link("h_onway", "on_the_way_b"))
        case .stuckOffline:
            return PathCopy("stuck_offline_t", "stuck_offline_l", sawRun, Link("h_offline", "stuck_offline_b"))
        case .stuckServer:
            return PathCopy("stuck_server_t", "stuck_server_l", sawRun, Link("h_noanswer", "stuck_server_b"))
        case .stuckUnknown:
            return PathCopy("stuck_unknown_t", "stuck_unknown_l", sawRun, Link("h_notyet", "stuck_unknown_b"))
        case .arrived:
            return PathCopy("arrived_t", "arrived_l", sawRun, Link("h_ok", "arrived_b"))
        case .arrivedNotCounted:
            return PathCopy("not_counted_t", notCounted(reason), sawRun, Link("h_ok", "not_counted_b"))
        case .backgroundOff:
            return PathCopy("background_t", "background_l", sawRun, Link("h_openonly", "background_b"))
        case .ready:
            return PathCopy("ready_t", "ready_l", sawRun, canRead)
        case .distanceOnly:
            return PathCopy("distance_only_t", "distance_only_l", Link("h_norun", "distance_only_a"), thisSide)
        case .otherApp:
            return PathCopy("other_t", "other_l", Link("h_nothing", "other_a"), canRead)
        case .ranNotSeen:
            return PathCopy("ran_t", "ran_l", Link("h_stops", "ran_a"),
                            path.second == .ok ? thisSide : Link("h_unproven", "b_ran_check"))
        case .waiting:
            return PathCopy("waiting_t", "waiting_l", should, canRead)
        case .waitingUnconfirmed:
            return PathCopy("unconfirmed_t", "unconfirmed_l", should, Link("h_unproven", "unconfirmed_b"))
        }
    }

    private static func notCounted(_ reason: String?) -> String {
        switch reason {
        case "duplicada": return "not_counted_duplicate"
        case "ritmo": return "not_counted_pace"
        case "sin_pulso": return "not_counted_pulse"
        case "a_mano": return "not_counted_manual"
        default: return "not_counted_other"
        }
    }

    /// The steps of the link that is missing; nil = none. `asked` = the person asked to see them.
    static func steps(_ pathCase: PathCase, source: RunSource, asked: Bool) -> String? {
        let appSteps = source == .apple ? "path.steps_ran_apple" : "watch.\(source.rawValue).steps"
        switch pathCase {
        case .step1, .distanceOnly: return appSteps
        case .otherApp: return asked ? appSteps : nil
        case .permissionDenied: return "path.steps_denied"
        case .runWithoutDistance: return "path.steps_distance"
        case .ranNotSeen: return source == .apple ? "path.steps_ran_apple" : "path.steps_ran"
        default: return asked && pathCase.offersRan ? (source == .apple ? "path.steps_ran_apple" : "path.steps_ran") : nil
        }
    }
}
