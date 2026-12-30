import SwiftUI
import AhiCore

/// Colors and the few pieces every «connect» screen shares. The fonts are text styles, so they follow Dynamic Type.
@MainActor
struct ConnectStyle {
    let settings: AppSettings

    var p: UIPalette { UIPalette(settings.palette) }
    /// Proven green, the run that travels and the dashed line of the sample (docs/muestras/conectar/final.html).
    var ok: Color { Color(RGB(settings.isLight ? 0x0B7A35 : 0x4CC47A)) }
    var okSoft: Color { Color(RGB(settings.isLight ? 0xDCEFDC : 0x153527)) }
    var line: Color { Color(RGB(settings.isLight ? 0xB9AB91 : 0x4D617B)) }
    var gold: Color { Color(RGB(0xF7B538)) }

    func tr(_ key: String) -> String { settings.tr(key) }
    /// A catalog text with names in it (`%1$@`, `%2$@`).
    func tr(_ key: String, _ args: String...) -> String { String(format: settings.tr(key), arguments: args) }

    func primary(_ text: String, id: String, enabled: Bool = true, action: @escaping () -> Void) -> some View {
        Button(action: action) {
            Text(text).font(.body.weight(.semibold)).foregroundStyle(enabled ? p.onAccent : p.ink2).multilineTextAlignment(.center)
                .padding(.horizontal, 12).padding(.vertical, 6).frame(maxWidth: .infinity, minHeight: 52)
                .background(enabled ? p.accent : p.surface, in: RoundedRectangle(cornerRadius: 16))
        }.disabled(!enabled).accessibilityIdentifier(id)
    }

    func link(_ text: String, id: String, action: @escaping () -> Void) -> some View {
        Button(action: action) {
            Text(text).font(.body.weight(.semibold)).foregroundStyle(p.accent).multilineTextAlignment(.center)
                .frame(maxWidth: .infinity, minHeight: 46).contentShape(Rectangle())
        }.accessibilityIdentifier(id)
    }

    /// A row that folds what is under it.
    func fold(_ text: String, open: Bool, color: Color, id: String, action: @escaping () -> Void) -> some View {
        Button(action: action) {
            HStack {
                Text(text).font(.body.weight(.medium))
                Spacer()
                Text(open ? "−" : "+").font(.title3)
            }
            .foregroundStyle(color).frame(minHeight: 48).contentShape(Rectangle())
        }
        .accessibilityIdentifier(id)
        .accessibilityAddTraits(open ? .isSelected : [])
    }

    func body2(_ text: String) -> some View {
        Text(text).font(.subheadline).foregroundStyle(p.ink2).fixedSize(horizontal: false, vertical: true)
    }

    func note(_ text: String) -> some View {
        Text(text).font(.footnote).foregroundStyle(p.ink2).multilineTextAlignment(.center).fixedSize(horizontal: false, vertical: true)
    }

    func card<C: View>(@ViewBuilder _ content: () -> C) -> some View {
        VStack(alignment: .leading, spacing: 10, content: content)
            .padding(16).frame(maxWidth: .infinity, alignment: .leading)
            .background(p.surface, in: RoundedRectangle(cornerRadius: 16))
    }

    /// The name of the app that saves the runs, as used inside a sentence.
    func appName(_ source: RunSource) -> String {
        switch source {
        case .apple: return tr("path.apple")
        case .other: return tr("path.your_watch_app")
        case .samsung: return "Samsung Health"
        case .pixel: return "Pixel Watch"
        default: return source.app?.rawValue ?? tr("watch.\(source.rawValue).name")
        }
    }
}
