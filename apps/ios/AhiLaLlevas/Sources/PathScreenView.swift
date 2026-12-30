import SwiftUI
import AhiCore

/// The tree with the title and line of the chosen source, its card and the buttons (twin of Android `PathScreen`). The model
/// decides; this only shows it.
struct PathScreenView: View {
    let style: ConnectStyle
    @ObservedObject var model: ConnectViewModel
    /// The main button.
    let act: () -> Void

    /// The least the card takes, so that the buttons stay where they are from one case to another.
    @ScaledMetric(relativeTo: .subheadline) private var cardHeight: CGFloat = 188

    private var path: ConnectionPath { model.path }
    private var words: PathWords { PathWords(style: style, model: model) }

    /// The main button only closes the screen here.
    static func leaves(_ path: ConnectionPath) -> Bool {
        [.arrived, .arrivedNotCounted, .ready, .waiting, .waitingUnconfirmed, .old].contains(path.pathCase)
    }

    var body: some View {
        let copy = PathCopy.of(path, source: model.source, words: words)
        VStack(alignment: .leading, spacing: 0) {
            slot(lines: 2, font: .title2.bold()) {
                Text(copy.title).font(.title2.bold()).foregroundStyle(style.p.ink)
                    .accessibilityAddTraits(.isHeader).accessibilityIdentifier("connect.title")
            }
            slot(lines: 3, font: .subheadline) {
                Text(copy.lead).font(.subheadline).foregroundStyle(style.p.ink2).accessibilityIdentifier("path.lead")
            }
            .padding(.top, 4)
            SourceTreePicture(style: style, model: model, words: words).padding(.top, 10)
            card(copy).padding(.top, 14)
            style.primary(mainLabel, id: path.pathCase == .step1 ? "watch.did" : "path.main",
                          enabled: path.pathCase != .checking && !model.busy, action: act).padding(.top, 14)
            // A slot that is there in every case.
            let ran = path.pathCase.offersRan
            let again = [.arrived, .arrivedNotCounted, .backgroundOff].contains(path.pathCase)
            style.link(style.tr(again ? "path.ran_again_button" : "path.ran_button"), id: "path.ran") { model.ran() }
                .opacity(ran ? 1 : 0).disabled(!ran).accessibilityHidden(!ran)
            // Before connecting there is nothing to add to.
            let adds = model.source != nil
            style.link(style.tr("path.add"), id: "connect.add") { model.peek = nil; model.asking = true }
                .opacity(adds ? 1 : 0).disabled(!adds).accessibilityHidden(!adds)
            if model.reconnectFailed {
                Text(style.tr("path.reconnect_failed")).font(.subheadline).foregroundStyle(style.p.error)
                    .fixedSize(horizontal: false, vertical: true).padding(.top, 8)
            }
        }
    }

    /// Room for `lines` of that font even when the text is shorter; a longer one grows.
    private func slot<C: View>(lines: Int, font: Font, @ViewBuilder _ content: () -> C) -> some View {
        ZStack(alignment: .topLeading) {
            Text(verbatim: " ").font(font).lineLimit(lines, reservesSpace: true).hidden().accessibilityHidden(true)
            content().fixedSize(horizontal: false, vertical: true)
        }
        .frame(maxWidth: .infinity, alignment: .leading)
    }

    private func card(_ copy: PathCopy) -> some View {
        style.card {
            VStack(alignment: .leading, spacing: 6) {
                Text(copy.cardTitle).font(.headline).foregroundStyle(style.p.ink).accessibilityAddTraits(.isHeader)
                Text(copy.cardText).font(.subheadline).lineSpacing(3).foregroundStyle(style.p.ink2)
                    .accessibilityIdentifier("path.steps")
            }
            .fixedSize(horizontal: false, vertical: true)
            .frame(maxWidth: .infinity, minHeight: cardHeight, alignment: .topLeading)
        }
    }

    private var mainLabel: String {
        if model.busy { return style.tr("path.b_looking") }
        switch path.action {
        case .pick, .changeSource: return style.tr("path.pick_other")
        case .runWithUs: return style.tr("path.run_with_us")
        case .openApp: return style.tr("path.did")   // no confirmed way to open another app from here
        case .givePermission:
            if path.pathCase == .permissionDistance { return style.tr("path.allow") }
            return style.tr(model.paused && path.pathCase == .step2 ? "path.reconnect" : "path.connect")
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
            case .ready, .waiting, .waitingUnconfirmed, .old: return style.tr("path.done_go")
            default: return style.tr("path.check")
            }
        }
    }
}

/// «Your sources»: every one with its word, when there are too many to draw.
struct PathListView: View {
    let style: ConnectStyle
    @ObservedObject var model: ConnectViewModel
    @Environment(\.dynamicTypeSize) private var typeSize

    var body: some View {
        let words = PathWords(style: style, model: model)
        VStack(alignment: .leading, spacing: 8) {
            Text(style.tr("path.all_t")).font(.title.bold()).foregroundStyle(style.p.ink)
                .accessibilityAddTraits(.isHeader).accessibilityIdentifier("connect.title")
            style.body2(style.tr("path.all_l"))
            ForEach(model.drawn, id: \.source) { found in
                Button { model.focus(found.source) } label: {
                    // At the largest sizes the word goes under the name.
                    let row = typeSize.isAccessibilitySize ? AnyLayout(VStackLayout(alignment: .leading, spacing: 2))
                        : AnyLayout(HStackLayout(spacing: 12))
                    row {
                        Text(words.name(found.source)).font(.body.weight(.medium)).foregroundStyle(style.p.ink)
                        if !typeSize.isAccessibilitySize { Spacer(minLength: 0) }
                        Text(words.word(found)).font(.footnote.weight(.semibold))
                            .foregroundStyle(found.isGood ? style.ok : style.p.ink2)
                    }
                    .multilineTextAlignment(.leading).frame(maxWidth: .infinity, alignment: .leading)
                    .padding(.horizontal, 14).padding(.vertical, 8).frame(minHeight: 60)
                    .background(style.p.surface, in: RoundedRectangle(cornerRadius: 16))
                }
                .accessibilityIdentifier("source.\(found.source.rawValue)")
                .accessibilityAddTraits(found.source == model.source ? .isSelected : [])
            }
        }
    }
}
