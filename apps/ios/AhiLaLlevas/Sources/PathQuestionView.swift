import SwiftUI
import AhiCore

/// «What do you run with?»: the two phone apps, the three watches, the rest folded, and «only with Ahí la Llevas».
struct PathQuestionView: View {
    let style: ConnectStyle
    /// This phone is already connected and only the choice is missing.
    let stillOn: Bool
    /// The sources already in the tree.
    let have: [RunSource]
    /// Connecting found nothing.
    let nothing: Bool
    /// Apple does not say whether reading was refused: there may be no runs, or a permission missing.
    let unsure: Bool
    let offer: Bool
    let pick: (RunSource) -> Void
    let health: () -> Void
    let alone: () -> Void
    @State private var more = false
    @Environment(\.dynamicTypeSize) private var typeSize

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text(style.tr(have.isEmpty ? "path.q_title" : "path.q_more_title")).font(.title.bold()).foregroundStyle(style.p.ink)
                .accessibilityAddTraits(.isHeader).accessibilityIdentifier("connect.title")
            style.body2(style.tr(!have.isEmpty ? "path.q_more_text" : nothing ? (unsure ? "path.nothing_unsure_l" : "path.nothing_l")
                                 : stillOn ? "path.q_still_on" : "path.q_text"))
            if nothing && unsure { style.link(style.tr("path.open_health"), id: "connect.health", action: health) }
            heading("path.q_apps")
            ForEach(RunSource.phoneApps, id: \.self) { option($0) }
            heading("path.q_watches")
            ForEach(RunSource.mainWatches, id: \.self) { option($0) }
            style.fold(style.tr("path.q_more"), open: more, color: style.p.accent, id: "connect.others") { more.toggle() }
                .padding(.horizontal, 14)
            if more { ForEach(RunSource.otherWatches, id: \.self) { option($0) } }
            // The first start needs this way out even when something was already detected.
            if have.isEmpty || offer {
                Button(action: alone) {
                    Text(style.tr("path.q_alone")).font(.subheadline).underline().foregroundStyle(style.p.ink2)
                        .frame(maxWidth: .infinity, minHeight: 48).contentShape(Rectangle())
                }.accessibilityIdentifier("connect.no")
            }
        }
    }

    private func heading(_ key: String) -> some View {
        Text(style.tr(key)).font(.footnote.weight(.medium)).foregroundStyle(style.p.ink2).padding(.top, 10)
            .accessibilityAddTraits(.isHeader)
    }

    @ViewBuilder private func added(_ source: RunSource) -> some View {
        if !have.isEmpty {
            Text(style.tr(have.contains(source) ? "path.q_have" : "path.q_add")).font(.footnote.weight(.semibold))
                .foregroundStyle(have.contains(source) ? style.ok : style.p.ink2)
        }
    }

    private func option(_ source: RunSource) -> some View {
        Button { pick(source) } label: {
            HStack(spacing: 14) {
                Image(systemName: source.isPhoneApp ? "figure.run" : "applewatch").font(.title2).foregroundStyle(style.p.accent)
                    .frame(width: 30).accessibilityHidden(true)
                VStack(alignment: .leading, spacing: 1) {
                    Text(style.tr("watch.\(source.rawValue).name")).font(.body.weight(.medium)).foregroundStyle(style.p.ink)
                    if !source.canConnect { Text(style.tr("path.q_android_only")).font(.footnote).foregroundStyle(style.p.ink2) }
                    // At the largest sizes it goes under the name: beside it, the name would be cut in pieces.
                    if typeSize.isAccessibilitySize { added(source) }
                }
                .multilineTextAlignment(.leading)
                Spacer(minLength: 0)
                if !typeSize.isAccessibilitySize { added(source) }
            }
            .padding(.horizontal, 14).padding(.vertical, 8).frame(minHeight: 60)
            .background(style.p.surface, in: RoundedRectangle(cornerRadius: 16))
        }
        .disabled(have.contains(source))
        .accessibilityIdentifier("watch.\(source.rawValue)")
    }
}
