import SwiftUI
import AhiCore

/// The names, words and data of the sources as they are said on screen.
@MainActor
struct PathWords {
    let style: ConnectStyle
    let model: ConnectViewModel

    private var locale: Locale { Locale(identifier: style.settings.language == "en" ? "en_US" : "es_MX") }

    /// The name under a box and in the sentences.
    func name(_ source: RunSource) -> String {
        source == .other ? style.tr("path.your_watch_app") : style.tr("watch.\(source.rawValue).name")
    }

    func word(_ found: TreeSource) -> String {
        if found.word == .old, let state = model.states.first(where: { $0.source == found.source }) {
            return style.tr("path.word.old", lastAgo(state))
        }
        return style.tr("path.word.\(found.word.rawValue)")
    }

    /// «3 months ago», «4 days ago».
    func ago(minutes: Int) -> String {
        let format = RelativeDateTimeFormatter()
        format.locale = locale
        format.unitsStyle = .full
        return format.localizedString(for: Date().addingTimeInterval(-Double(minutes) * 60), relativeTo: Date())
    }

    /// How long ago the newest run of this source was, on the phone or on the server.
    func lastAgo(_ s: PhoneState) -> String {
        let end = PathGatherer.newestKnown(s) ?? s.now
        return ago(minutes: max(0, Int(s.now.timeIntervalSince(end) / 60)))
    }

    /// «Garmin and Strava», «Garmin, Strava and 3 more».
    func names(_ list: [String]) -> String {
        switch list.count {
        case 0: return ""
        case 1: return list[0]
        case 2: return style.tr("path.names_two", list[0], list[1])
        case 3: return style.tr("path.names_three", list[0], list[1], list[2])
        default: return style.tr("path.names_more", list[0], list[1], "\(list.count - 2)")
        }
    }

    /// The sources with a run somewhere.
    var withRuns: [String] {
        model.states.filter { PathGatherer.newestKnown($0) != nil }.compactMap(\.source).map(name)
    }

    /// The run behind the data: what the server has, or else what the phone holds.
    func run(_ s: PhoneState) -> (meters: Double?, seconds: Int, end: Date)? {
        guard let source = s.source else { return nil }
        let pathCase = model.path(of: s).pathCase
        if [.arrived, .arrivedNotCounted, .backgroundOff, .step2].contains(pathCase), let there = PathGatherer.there(s) {
            return (there.km * 1000, there.durationS, there.endedAt)
        }
        return s.read.flatMap { PathGatherer.newest(source, $0, alone: s.alone)?.run }.map { ($0.meters, $0.seconds, $0.end) }
    }

    func distance(_ meters: Double?) -> String? {
        guard let meters, meters > 0 else { return nil }
        return String(format: "%.2f km", locale: locale, meters / 1000)
    }

    /// «5.04 km · 41:16 · today, 7:30».
    func data(_ s: PhoneState) -> String {
        guard let run = run(s) else { return "" }
        var out = [distance(run.meters)].compactMap { $0 }
        if run.seconds > 0 {
            out.append(Duration.seconds(run.seconds).formatted(.time(pattern: run.seconds >= 3600 ? .hourMinuteSecond : .minuteSecond)))
        }
        let time = run.end.formatted(.dateTime.hour().minute().locale(locale))
        out.append(Calendar.current.isDateInToday(run.end) ? style.tr("path.today", time)
                   : run.end.formatted(.dateTime.day().month(.abbreviated).locale(locale)))
        return out.joined(separator: " · ")
    }

    /// «Garmin keeps working.»: the other sources that are good; empty when there is none.
    func rest(of source: RunSource) -> String {
        let good = model.drawn.filter { $0.isGood && $0.source != source }.map { name($0.source) }
        if good.isEmpty { return "" }
        return good.count == 1 ? style.tr("path.rest_one", good[0]) : style.tr("path.rest_two", good[0], good[1])
    }
}

/// What the chosen source's case says (twin of Android `PathTexts`): title, line and card. `%1$@` in the catalog is the
/// source's name.
@MainActor
struct PathCopy {
    let title: String
    let lead: String
    let cardTitle: String
    let cardText: String

    /// `source` nil = the tree is still empty.
    static func of(_ path: ConnectionPath, source: RunSource?, words: PathWords) -> PathCopy {
        let style = words.style
        let model = words.model
        let state = model.state
        let name = source.map(words.name) ?? ""
        let copy = chosen(path, source: source, name: name, state: state, words: words)
        // Right after connecting, the title says what was found.
        guard model.found, model.peek == nil, !words.withRuns.isEmpty else { return copy }
        return PathCopy(title: style.tr("path.found_t", words.names(words.withRuns)), lead: style.tr("path.found_l"),
                        cardTitle: copy.cardTitle, cardText: copy.cardText)
    }

    private static func chosen(_ path: ConnectionPath, source: RunSource?, name: String, state: PhoneState,
                               words: PathWords) -> PathCopy {
        let style = words.style
        let model = words.model
        let data = words.data(state)
        let rest = source.map(words.rest) ?? ""
        func say(_ key: String, _ more: String...) -> String {
            String(format: style.tr("path.\(key)"), arguments: [name] + more)
        }
        func line(_ parts: String...) -> String { parts.filter { !$0.isEmpty }.joined(separator: " ") }
        /// A link of the path: what is missing and, when there are any, the steps.
        func detail(_ head: String, _ body: String...) -> (String, String) {
            (say(head), line(body.map { say($0) }.joined(separator: " ")))
        }
        func copy(_ title: String, _ lead: String, _ card: (String, String)) -> PathCopy {
            PathCopy(title: title, lead: lead, cardTitle: card.0, cardText: card.1)
        }
        let steps = source.map { $0 == .apple ? say("steps_ran_apple") : style.tr("watch.\($0.rawValue).steps") } ?? ""
        let checkRun = source == .apple ? say("steps_ran_apple") : say("steps_ran")

        switch path.pathCase {
        case .choose:   // drawn as the question, never here
            return copy(say("q_title"), say("q_text"), ("", ""))
        case .incompatible:
            return copy(say("incompatible_t"), say("incompatible_l"), detail("h_cant", "incompatible_a", "incompatible_b"))
        case .healthUnsupported, .healthMissing:   // Apple Health is never «missing»: it is there or the device has none
            return copy(say("unsupported_t"), say("unsupported_l"), detail("h_cut", "unsupported_a", "unsupported_b"))
        case .appMissing:
            return copy(say("app_missing_t"), say("app_missing_l"), detail("h_stops", "app_missing_a"))
        case .step1:
            return copy(say("step1_t"), line(rest, say("step1_l")), (say("card_how"), steps))
        case .connectHealth, .step2:
            // It had arrived: only the phone's health is missing, and one tap brings all of them back.
            if path.pathCase == .step2, model.paused {
                return copy(style.tr("connect.again.title"), say("paused_l"),
                            (say("card_paused_t"), words.data(state).isEmpty ? say("card_paused_none") : say("card_paused_b", words.data(state))))
            }
            return copy(say("connect_health_t"), say("connect_health_l"), (say("card_health_t"), style.tr("connect.reads.only")))
        case .old:
            return copy(say("old_t"), say("old_l"), (say("card_old_t", words.lastAgo(state)), say("card_old_b") + "\n" + steps))
        case .connectFailed:
            return copy(say("connect_failed_t"), say("connect_failed_l"), detail("h_stops", "connect_failed_b"))
        case .permissionDenied:
            return copy(say("denied_t"), say("denied_l"), (say("h_stops"), say("steps_denied")))
        case .permissionDistance:
            return copy(say("no_distance_t"), say("no_distance_l"), detail("h_stops", "no_distance_b"))
        case .account:
            return copy(say("account_t"), say("account_l"), detail("h_stops", "account_b"))
        case .checking:
            if source == nil || model.searching {
                return copy(say("looking_apps_t"), say("checking_l"), detail("card_wait_t", "card_looking_apps"))
            }
            return copy(say("checking_t"), rest.isEmpty ? say("checking_l") : rest, detail("card_wait_t", "card_wait_b"))
        case .runWithoutDistance:
            return copy(say("run_no_distance_t"), say("run_no_distance_l"), (say("h_nodistance"), say("steps_distance")))
        case .onTheWay:
            return copy(say("on_the_way_t"), say("on_the_way_l"), (say("h_onway"), line(data, say("on_the_way_b"))))
        case .stuckOffline:
            return copy(say("stuck_offline_t"), say("stuck_offline_l"), (say("h_offline"), line(data, say("stuck_offline_b"))))
        case .stuckServer:
            return copy(say("stuck_server_t"), say("stuck_server_l"), (say("h_noanswer"), line(data, say("stuck_server_b"))))
        case .stuckUnknown:
            return copy(say("stuck_unknown_t"), say("stuck_unknown_l"), (say("h_notyet"), line(data, say("stuck_unknown_b"))))
        case .arrived:
            let good = model.drawn.filter(\.isGood).count
            let all = model.drawn.allSatisfy { $0.isGood || $0.pathCase == .old }
            let title = all && good > 1 ? style.tr("path.arrived_many_t", "\(good)") : say("arrived_t")
            let lead = model.drawn.count == 1 ? say("arrived_l") : say(all ? "arrived_many_l" : "arrived_among_l")
            return copy(title, lead, (say("arrived_t"), say("card_ok_b", data)))
        case .arrivedNotCounted:
            return copy(say("not_counted_t"), say(notCounted(state.llegada?.reason)), (say("card_run_t"), line(data.hasSuffix(".") || data.isEmpty ? data : data + ".", say("not_counted_b"))))
        case .backgroundOff:
            return copy(say("background_t"), say("background_l"), detail("h_openonly", "background_b"))
        case .ready:
            let run = words.run(state)
            let when = run.map { words.ago(minutes: max(0, Int(Date().timeIntervalSince($0.end) / 60))) } ?? ""
            let far = run.flatMap { words.distance($0.meters) } ?? ""
            return copy(say("ready_t"), say("ready_l"), (say("card_seen_t"), say("card_seen_b", when, far)))
        case .distanceOnly:
            return copy(say("distance_only_t"), say("distance_only_l"), (say("h_norun"), steps))
        case .ranNotSeen:
            return copy(say("ran_t"), rest.isEmpty ? say("ran_l") : rest, (say("card_bad_t"), checkRun))
        case .waiting:
            return copy(say("waiting_t"), line(rest, say("waiting_l")), detail("card_none_t", "card_none_b"))
        case .waitingUnconfirmed:
            return copy(say("waiting_t"), line(rest, say("unconfirmed_l")), detail("card_none_t", "card_none_b"))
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
}
