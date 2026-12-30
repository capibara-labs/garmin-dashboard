import SwiftUI
import AhiCore

/// The picture of the path with its title, one line, the steps of the missing link and one main button (twin of Android
/// `PathScreen`). The model decides; this only shows it.
struct PathScreenView: View {
    let style: ConnectStyle
    @ObservedObject var model: ConnectViewModel
    let source: RunSource
    /// The main button.
    let act: () -> Void

    @ScaledMetric(relativeTo: .title2) private var titleHeight: CGFloat = 58
    @ScaledMetric(relativeTo: .subheadline) private var leadHeight: CGFloat = 62

    private var path: ConnectionPath { model.path }
    /// What cannot connect is the watch itself, not its app.
    private var app: String {
        path.pathCase == .incompatible ? style.tr("watch.\(source.rawValue).name") : style.appName(source)
    }
    private var other: String { model.otherOrigin.map(ConnectModel.appLabel) ?? "" }

    var body: some View {
        let copy = PathCopy.of(path, source: source, reason: model.state.llegada?.reason)
        VStack(alignment: .leading, spacing: 0) {
            Text(say(copy.title)).font(.title2.bold()).foregroundStyle(style.p.ink).fixedSize(horizontal: false, vertical: true)
                .frame(maxWidth: .infinity, minHeight: titleHeight, alignment: .topLeading)
                .accessibilityAddTraits(.isHeader).accessibilityIdentifier("connect.title")
            style.body2(say(copy.lead)).frame(maxWidth: .infinity, minHeight: leadHeight, alignment: .topLeading)
                .padding(.bottom, 8).accessibilityIdentifier("path.lead")
            picture(copy)
            if let key = PathCopy.steps(path.pathCase, source: source, asked: model.stepsAsked) {
                style.card {
                    Text(say(key)).font(.subheadline).lineSpacing(3).foregroundStyle(style.p.ink)
                        .fixedSize(horizontal: false, vertical: true).accessibilityIdentifier("path.steps")
                }.padding(.top, 12)
            }
            style.primary(mainLabel, id: path.pathCase == .step1 ? "watch.did" : "path.main",
                          enabled: path.pathCase != .checking && !model.busy, action: act).padding(.top, 14)
            if path.pathCase.offersRan {
                let again = [.arrived, .arrivedNotCounted, .backgroundOff].contains(path.pathCase)
                style.link(style.tr(again ? "path.ran_again_button" : "path.ran_button"), id: "path.ran") { model.ran() }
            } else if path.pathCase == .otherApp {
                style.link(say("path.see_steps"), id: "path.see_steps") { model.stepsAsked.toggle() }
            }
            if model.reconnectFailed {
                Text(style.tr("path.reconnect_failed")).font(.subheadline).foregroundStyle(style.p.error)
                    .fixedSize(horizontal: false, vertical: true).padding(.top, 8)
            }
        }
    }

    private func say(_ key: String) -> String { style.tr(key, app, other) }

    private func picture(_ copy: PathCopy) -> some View {
        let names = [app, style.tr("path.hub"), style.tr("path.us")]
        func link(_ at: Int, _ text: PathCopy.Link, _ look: LinkLook, _ chips: [String]) -> PathPicture.Link {
            let body = say(text.body)
            return PathPicture.Link(look: look, head: say(text.head), text: body, chips: chips,
                                    sentence: style.tr("path.a11y_link", names[at], names[at + 1], say(text.head),
                                                       chips.isEmpty ? body : chips.joined(separator: ", ")))
        }
        func good(_ look: LinkLook) -> Bool { look == .ok || look == .live }
        return PathPicture(style: style, nodes: [
            .init(symbol: source.isPhoneApp ? "figure.run" : "applewatch", name: names[0], note: style.tr("path.node_source"),
                  proven: good(path.first)),
            .init(symbol: "heart", name: names[1], note: style.tr("path.node_health"), proven: good(path.second)),
            .init(symbol: nil, name: names[2], note: style.tr("path.node_us"), proven: false),
        ], links: [link(0, copy.first, path.first, chips), link(1, copy.second, path.second, [])], distance: chips.first { $0.hasSuffix(" km") })
    }

    /// The data beside the first link: what the server has, or else what the phone holds.
    private var chips: [String] {
        if [.arrived, .arrivedNotCounted, .backgroundOff].contains(path.pathCase) {
            return model.state.llegada.map { chips(meters: $0.km * 1000, seconds: $0.durationS, end: $0.endedAt) } ?? []
        }
        guard path.first == .live, let found = model.state.read.flatMap({ PathGatherer.newest(source, $0) }) else { return [] }
        return chips(meters: found.run.meters, seconds: found.run.seconds, end: found.run.end)
    }

    private func chips(meters: Double?, seconds: Int, end: Date) -> [String] {
        let locale = Locale(identifier: style.settings.language == "en" ? "en_US" : "es_MX")
        var out: [String] = []
        if let meters, meters > 0 { out.append(String(format: "%.2f km", locale: locale, meters / 1000)) }
        if seconds > 0 {
            out.append(Duration.seconds(seconds).formatted(.time(pattern: seconds >= 3600 ? .hourMinuteSecond : .minuteSecond)))
        }
        let time = end.formatted(.dateTime.hour().minute().locale(locale))
        out.append(Calendar.current.isDateInToday(end) ? style.tr("path.today", time)
                   : end.formatted(.dateTime.day().month(.abbreviated).locale(locale)))
        return out
    }

    private var mainLabel: String {
        if model.busy { return style.tr("path.b_looking") }
        switch path.action {
        case .pick, .changeSource:
            if path.pathCase == .otherApp, let found = model.otherSource { return style.tr("path.run_with", style.appName(found)) }
            return style.tr("path.pick_other")
        case .runWithUs: return style.tr("path.run_with_us")
        case .openApp: return style.tr("path.did")   // no confirmed way to open another app from here
        case .givePermission: return style.tr("path.allow")
        case .retry: return style.tr("path.retry")
        case .healthSettings: return style.tr("path.open_permissions")
        case .steps: return style.tr(path.pathCase == .runWithoutDistance ? "path.open_health" : "path.check_again")
        case .reconnect: return style.tr("path.reconnect")
        case .installHealth, .giveBackground: return style.tr("path.allow_background")
        case .none:
            switch path.pathCase {
            case .checking: return style.tr("path.b_looking")
            case .arrived: return style.tr("path.see_run")
            case .arrivedNotCounted: return style.tr(model.offer ? "connect.next" : "path.done")
            default: return style.tr("path.check")
            }
        }
    }
}
