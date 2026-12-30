import SwiftUI
import AhiCore

/// The picture: app or watch, Apple Health, Ahí la Llevas, and the two links between them. Its height is the same in every
/// case at a given text size (twin of Android `PathPicture`). Each link is one VoiceOver sentence.
struct PathPicture: View {
    struct Node {
        let symbol: String?   // nil = our own mark
        let name: String
        let note: String
        let proven: Bool
    }

    struct Link {
        let look: LinkLook
        let head: String
        let text: String
        /// Replace the text: the real data of the run.
        var chips: [String] = []
        /// What VoiceOver says.
        let sentence: String
    }

    let style: ConnectStyle
    let nodes: [Node]
    let links: [Link]
    /// The distance of the run, travelling down the live links; nil = a plain dot.
    var distance: String?

    private static let column: CGFloat = 64
    @ScaledMetric(relativeTo: .footnote) private var scaledRoad: CGFloat = 96
    private var road: CGFloat { max(96, scaledRoad) }

    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            node(nodes[0])
            row(links[0], id: "path.link1", late: false)
            node(nodes[1])
            row(links[1], id: "path.link2", late: true)
            node(nodes[2])
        }
        // Past this size the words no longer fit beside the line; the title, the steps and the buttons keep growing.
        .dynamicTypeSize(...DynamicTypeSize.accessibility2)
    }

    private func node(_ node: Node) -> some View {
        HStack(spacing: 14) {
            let us = node.symbol == nil
            let dark = Color(RGB(0x14202E))
            ZStack {
                RoundedRectangle(cornerRadius: 21).fill(us ? dark : style.p.surface)
                if let symbol = node.symbol {
                    Image(systemName: symbol).font(.system(size: 28)).foregroundStyle(style.p.accent)
                } else {
                    Image("BrandMark").resizable().scaledToFit().frame(width: 50, height: 50)
                }
                RoundedRectangle(cornerRadius: 21).strokeBorder(node.proven ? style.ok : us ? dark : style.line, lineWidth: 3)
            }
            .frame(width: Self.column, height: Self.column)
            VStack(alignment: .leading, spacing: 1) {
                Text(node.name).font(.headline).foregroundStyle(style.p.ink)
                Text(node.note).font(.footnote).foregroundStyle(style.p.ink2)
            }
            .fixedSize(horizontal: false, vertical: true)
            Spacer(minLength: 0)
        }
        .accessibilityHidden(true)   // the links say the whole sentence
    }

    private func row(_ link: Link, id: String, late: Bool) -> some View {
        HStack(spacing: 14) {
            Road(style: style, look: link.look, late: late, distance: distance).frame(width: Self.column, height: road)
            VStack(alignment: .leading, spacing: 3) {
                Text(link.head).font(.subheadline.weight(.semibold)).foregroundStyle(tone(link.look)).lineLimit(2)
                if link.chips.isEmpty {
                    Text(link.text).font(.footnote).foregroundStyle(style.p.ink2).lineLimit(3)
                } else {
                    VStack(alignment: .leading, spacing: 4) {
                        HStack(spacing: 5) { ForEach(link.chips.prefix(2), id: \.self) { chip($0) } }
                        HStack(spacing: 5) { ForEach(link.chips.dropFirst(2), id: \.self) { chip($0) } }
                    }
                }
            }
            .minimumScaleFactor(0.7)
            .frame(maxWidth: .infinity, alignment: .leading)
        }
        .frame(height: road)
        .contentShape(Rectangle())
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(link.sentence)
        .accessibilityIdentifier(id)
    }

    private func chip(_ text: String) -> some View {
        Text(text).font(.footnote.weight(.semibold)).foregroundStyle(style.p.ink).lineLimit(1)
            .padding(.horizontal, 8).padding(.vertical, 3).background(style.okSoft, in: RoundedRectangle(cornerRadius: 8))
    }

    private func tone(_ look: LinkLook) -> Color {
        switch look {
        case .ok, .live: return style.ok
        case .broken: return style.p.error
        case .off, .assumed: return style.p.ink
        }
    }
}

/// One link: dashed (to do), dotted with a clock (not seen yet), solid green (checked), with the run travelling, or cut.
private struct Road: View {
    let style: ConnectStyle
    let look: LinkLook
    let late: Bool
    let distance: String?
    @Environment(\.accessibilityReduceMotion) private var still

    var body: some View {
        GeometryReader { g in
            let x = g.size.width / 2
            let h = g.size.height
            ZStack {
                switch look {
                case .off:
                    segment(x, 0, h).stroke(style.line, style: StrokeStyle(lineWidth: 8, dash: [8, 9]))
                case .assumed:
                    segment(x, 0, h).stroke(style.p.ink2, style: StrokeStyle(lineWidth: 5, dash: [5, 9]))
                    mark("clock", fill: style.p.background, ink: style.p.ink2).position(x: x, y: h / 2)
                case .ok:
                    segment(x, 0, h).stroke(style.ok, lineWidth: 8)
                    mark("checkmark", fill: style.ok, ink: style.p.background).position(x: x, y: h / 2)
                case .live:
                    segment(x, 0, h).stroke(style.ok, lineWidth: 8)
                    if still {
                        runner.position(x: x, y: h / 2)
                    } else {
                        TimelineView(.animation) { time in
                            let turn = time.date.timeIntervalSinceReferenceDate / 2.8 + (late ? 0.5 : 0)
                            runner.position(x: x, y: h * (0.08 + 0.84 * (turn - turn.rounded(.down))))
                        }
                    }
                case .broken:
                    segment(x, 0, h * 0.3).stroke(style.p.error, lineWidth: 8)
                    segment(x, h * 0.7, h).stroke(style.p.error, lineWidth: 8)
                    mark("exclamationmark", fill: style.p.error, ink: style.p.background).position(x: x, y: h / 2)
                }
            }
        }
    }

    @ViewBuilder private var runner: some View {
        if let distance {
            Text(distance).font(.system(size: 12, weight: .bold)).foregroundStyle(Color(RGB(0x111A24))).lineLimit(1).fixedSize()
                .padding(.horizontal, 7).padding(.vertical, 5).background(style.gold, in: Capsule())
        } else {
            Circle().fill(style.gold).frame(width: 22, height: 22).overlay(Circle().stroke(style.p.background, lineWidth: 2))
        }
    }

    private func segment(_ x: CGFloat, _ from: CGFloat, _ to: CGFloat) -> Path {
        Path { $0.move(to: CGPoint(x: x, y: from)); $0.addLine(to: CGPoint(x: x, y: to)) }
    }

    private func mark(_ symbol: String, fill: Color, ink: Color) -> some View {
        ZStack {
            Circle().fill(fill)
            if look == .assumed { Circle().stroke(ink, lineWidth: 2) }
            Image(systemName: symbol).font(.system(size: 13, weight: .bold)).foregroundStyle(ink)
        }
        .frame(width: 28, height: 28)
    }
}
