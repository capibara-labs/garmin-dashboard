import SwiftUI
import AhiCore

/// «What do you run with?»: the two phone apps, the three watches, the rest folded, and «only with Ahí la Llevas».
struct PathQuestionView: View {
    let style: ConnectStyle
    /// Signing out dropped a working connection.
    let reconnect: Bool
    /// This phone is already connected and only the choice is missing.
    let stillOn: Bool
    let pick: (RunSource) -> Void
    let alone: () -> Void
    @State private var more = false

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text(style.tr(reconnect ? "connect.again.title" : "path.q_title")).font(.title.bold()).foregroundStyle(style.p.ink)
                .accessibilityAddTraits(.isHeader).accessibilityIdentifier("connect.title")
            style.body2(style.tr(stillOn ? "path.q_still_on" : reconnect ? "connect.again.text" : "path.q_text"))
            heading("path.q_apps")
            ForEach(RunSource.phoneApps, id: \.self) { option($0) }
            heading("path.q_watches")
            ForEach(RunSource.mainWatches, id: \.self) { option($0) }
            style.fold(style.tr("path.q_more"), open: more, color: style.p.accent, id: "connect.others") { more.toggle() }
                .padding(.horizontal, 14)
            if more { ForEach(RunSource.otherWatches, id: \.self) { option($0) } }
            Button(action: alone) {
                Text(style.tr("path.q_alone")).font(.subheadline).underline().foregroundStyle(style.p.ink2)
                    .frame(maxWidth: .infinity, minHeight: 48).contentShape(Rectangle())
            }.accessibilityIdentifier("connect.no")
        }
    }

    private func heading(_ key: String) -> some View {
        Text(style.tr(key)).font(.footnote.weight(.medium)).foregroundStyle(style.p.ink2).padding(.top, 10)
            .accessibilityAddTraits(.isHeader)
    }

    private func option(_ source: RunSource) -> some View {
        Button { pick(source) } label: {
            HStack(spacing: 14) {
                Image(systemName: source.isPhoneApp ? "figure.run" : "applewatch").font(.title2).foregroundStyle(style.p.accent)
                    .frame(width: 30).accessibilityHidden(true)
                VStack(alignment: .leading, spacing: 1) {
                    Text(style.tr("watch.\(source.rawValue).name")).font(.body.weight(.medium)).foregroundStyle(style.p.ink)
                    if !source.canConnect { Text(style.tr("path.q_android_only")).font(.footnote).foregroundStyle(style.p.ink2) }
                }
                Spacer(minLength: 0)
            }
            .padding(.horizontal, 14).padding(.vertical, 8).frame(minHeight: 60)
            .background(style.p.surface, in: RoundedRectangle(cornerRadius: 16))
        }.accessibilityIdentifier("watch.\(source.rawValue)")
    }
}
