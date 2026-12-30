import SwiftUI
import AhiCore

/// The tree: the sources in columns, a branch from each to Apple Health, one trunk to Ahí la Llevas. Its height is the same in
/// every case at a given text size (twin of Android `PathPicture`). Each source is one VoiceOver sentence.
struct SourceTreePicture: View {
    let style: ConnectStyle
    @ObservedObject var model: ConnectViewModel
    let words: PathWords

    private static let box: CGFloat = 64

    var body: some View {
        let tree = model.tree
        let drawn = model.drawn
        let shown = tree.visible.compactMap { id in drawn.first { $0.source == id } }
        let columns = shown.count + (tree.more > 0 ? 1 : 0)
        // Nothing found yet: one empty node, and the two links of the phone's health alone.
        let link = shown.isEmpty ? model.path.second : tree.trunk
        VStack(spacing: 0) {
            HStack(alignment: .top, spacing: 0) {
                ForEach(shown, id: \.source) { column($0) }
                if tree.more > 0 { moreColumn(tree.more) }
                if shown.isEmpty { emptyColumn }
            }
            branches(shown, columns: columns, hidden: tree.more > 0 ? tree.hiddenPending : nil)
                .frame(height: 92).accessibilityHidden(true)
            VStack(spacing: 0) {
                hub(style.tr("path.hub"), proven: link == .ok || link == .live, us: false)
                trunk(link).frame(height: 72)
                hub(style.tr("path.us"), proven: false, us: true)
            }
            .accessibilityElement(children: .ignore)
            .accessibilityLabel(style.tr("path.a11y_trunk", style.tr("path.trunk.\(link.rawValue)")))
            .accessibilityIdentifier("path.trunk")
        }
        // Past this size the words no longer fit in the columns; the title, the card and the buttons keep growing.
        .dynamicTypeSize(...DynamicTypeSize.xxxLarge)
    }

    // MARK: the columns

    private func column(_ found: TreeSource) -> some View {
        let selected = found.source == model.source
        let good = found.first == .ok || found.first == .live
        let edge = good ? style.ok : found.first == .broken ? style.p.error : style.line
        return Button { model.focus(found.source) } label: {
            node(edge: edge, name: words.name(found.source), note: words.word(found),
                 tone: good && found.isGood ? style.ok : found.first == .broken || found.second == .broken ? style.p.error : style.p.ink2,
                 strong: found.isGood || found.first == .broken, selected: selected) {
                Image(systemName: found.source.isPhoneApp ? "figure.run" : "applewatch").font(.system(size: 28))
                    .foregroundStyle(style.p.accent)
            }
        }
        .buttonStyle(.plain)
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(style.tr("path.a11y_source", words.name(found.source), words.word(found)))
        .accessibilityIdentifier("source.\(found.source.rawValue)")
        .accessibilityAddTraits(selected ? [.isButton, .isSelected] : .isButton)
    }

    private var emptyColumn: some View {
        node(edge: style.line, dashed: true, name: style.tr("path.your_sources"), note: " ", tone: style.p.ink2, strong: false,
             selected: false) {
            Image(systemName: "apps.iphone").font(.system(size: 28)).foregroundStyle(style.p.accent)
        }
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(style.tr("path.your_sources"))
        .accessibilityIdentifier("source.none")
    }

    private func moreColumn(_ more: Int) -> some View {
        Button { model.showingAll = true } label: {
            node(edge: style.line, dashed: true, name: style.tr("path.more_node"), note: style.tr("path.see_all"), tone: style.p.ink2,
                 strong: false, selected: false) {
                Text(verbatim: "+\(more)").font(.system(size: 20, weight: .bold)).foregroundStyle(style.p.accent)
            }
        }
        .buttonStyle(.plain)
        .accessibilityIdentifier("source.more")
    }

    private func node<Icon: View>(edge: Color, dashed: Bool = false, name: String, note: String, tone: Color, strong: Bool,
                                  selected: Bool, @ViewBuilder icon: () -> Icon) -> some View {
        VStack(spacing: 0) {
            ZStack {
                RoundedRectangle(cornerRadius: 21).fill(style.p.surface)
                icon()
                RoundedRectangle(cornerRadius: 21).strokeBorder(edge, style: StrokeStyle(lineWidth: 3, dash: dashed ? [6, 5] : []))
            }
            .frame(width: Self.box, height: Self.box)
            // Two lines for the name in every column, so the words under them stay level.
            ZStack {
                Text(verbatim: " ").lineLimit(2, reservesSpace: true).hidden()
                Text(name).multilineTextAlignment(.center).minimumScaleFactor(0.7).lineLimit(2)
            }
            .font(.subheadline.weight(.semibold)).foregroundStyle(style.p.ink).padding(.top, 6)
            ZStack {
                Text(verbatim: " ").lineLimit(2, reservesSpace: true).hidden()
                Text(note).multilineTextAlignment(.center).minimumScaleFactor(0.7).lineLimit(2)
            }
            .font(.footnote.weight(strong ? .semibold : .regular)).foregroundStyle(tone)
        }
        .padding(.vertical, 8).padding(.horizontal, 2)
        .frame(maxWidth: .infinity)
        .background(selected ? style.p.surface : .clear, in: RoundedRectangle(cornerRadius: 18))
        .contentShape(Rectangle())
    }

    // MARK: the lines

    /// `hidden`: nil = no «+N»; true = one behind it is not good.
    private func branches(_ shown: [TreeSource], columns: Int, hidden: Bool?) -> some View {
        GeometryReader { g in
            let w = g.size.width
            let line = { (i: Int) in TreeLine(from: w * (CGFloat(i) + 0.5) / CGFloat(max(columns, 1)), to: w / 2, height: g.size.height) }
            // The good ones are drawn last, on top of the rest.
            let order = shown.indices.sorted { !shown[$0].isGood && shown[$1].isGood }
            ZStack {
                if shown.isEmpty { Road(style: style, look: model.path.first, line: line(0), pill: nil) }
                if let hidden { Road(style: style, look: hidden ? .assumed : .ok, line: line(columns - 1), pill: nil) }
                ForEach(order, id: \.self) { i in
                    Road(style: style, look: shown[i].first, line: line(i), pill: pill(shown[i]))
                }
                ForEach(order, id: \.self) { i in
                    if let text = pill(shown[i]) { Runner(style: style, line: line(i), text: text, delay: Double(i) * 1.1) }
                }
            }
        }
    }

    private func trunk(_ look: LinkLook) -> some View {
        GeometryReader { g in
            // The chosen one's run, or else the first one that travels.
            let drawn = model.drawn
            let travelling = drawn.first { $0.source == model.source && pill($0) != nil } ?? drawn.first { pill($0) != nil }
            let line = TreeLine(from: g.size.width / 2, to: g.size.width / 2, height: g.size.height)
            let text = look == .live ? travelling.flatMap(pill) : nil
            ZStack {
                Road(style: style, look: look, line: line, pill: text)
                if let text { Runner(style: style, line: line, text: text, delay: 1.5) }
            }
        }
    }

    /// The distance that travels: a run that arrives, and not an old one.
    private func pill(_ found: TreeSource) -> String? {
        guard found.first == .live, let state = model.states.first(where: { $0.source == found.source }) else {
            return nil
        }
        return words.distance(words.run(state)?.meters)
    }

    private func hub(_ name: String, proven: Bool, us: Bool) -> some View {
        let dark = Color(RGB(0x14202E))
        return HStack(spacing: 12) {
            Color.clear.frame(maxWidth: .infinity, maxHeight: 0)
            ZStack {
                RoundedRectangle(cornerRadius: 21).fill(us ? dark : style.p.surface)
                if us {
                    Image("BrandMark").resizable().scaledToFit().frame(width: 50, height: 50)
                } else {
                    Image(systemName: "heart").font(.system(size: 28)).foregroundStyle(style.p.accent)
                }
                RoundedRectangle(cornerRadius: 21).strokeBorder(proven ? style.ok : us ? dark : style.line, lineWidth: 3)
            }
            .frame(width: Self.box, height: Self.box)
            Text(name).font(.subheadline.weight(.semibold)).foregroundStyle(style.p.ink).lineLimit(2).minimumScaleFactor(0.7)
                .frame(maxWidth: .infinity, alignment: .leading)
        }
        .frame(height: Self.box)
    }
}

/// From the top at `from` down to `to`, as a curve (straight when both are the same).
private struct TreeLine: Shape {
    let from: CGFloat
    let to: CGFloat
    let height: CGFloat

    func path(in rect: CGRect) -> Path {
        Path {
            $0.move(to: CGPoint(x: from, y: 0))
            $0.addCurve(to: CGPoint(x: to, y: height), control1: CGPoint(x: from, y: height * 0.63),
                        control2: CGPoint(x: to, y: height * 0.37))
        }
    }

    /// The point at `t` of the curve.
    func point(_ t: CGFloat) -> CGPoint {
        let u = 1 - t
        let a = u * u * u, b = 3 * u * u * t, c = 3 * u * t * t, d = t * t * t
        return CGPoint(x: (a + b) * from + (c + d) * to, y: b * height * 0.63 + c * height * 0.37 + d * height)
    }
}

/// One line: dashed (to do), dotted with a clock (not seen yet), solid green (checked), with the run travelling, or cut.
private struct Road: View {
    let style: ConnectStyle
    let look: LinkLook
    let line: TreeLine
    /// The distance that travels down a live line; with «Reduce Motion» it does not, and the line has its check mark.
    let pill: String?
    @Environment(\.accessibilityReduceMotion) private var still

    var body: some View {
        ZStack {
            switch look {
            case .off:
                line.stroke(style.line, style: StrokeStyle(lineWidth: 8, dash: [8, 9]))
            case .assumed:
                line.stroke(style.p.ink2, style: StrokeStyle(lineWidth: 5, dash: [5, 9]))
                mark("clock", fill: style.p.background, ink: style.p.ink2)
            case .ok, .live:
                line.stroke(style.ok, lineWidth: 8)
                if look != .live || pill == nil || still { mark("checkmark", fill: style.ok, ink: style.p.background) }
            case .broken:
                line.trim(from: 0, to: 0.32).stroke(style.p.error, lineWidth: 8)
                line.trim(from: 0.68, to: 1).stroke(style.p.error, lineWidth: 8)
                mark("exclamationmark", fill: style.p.error, ink: style.p.background)
            }
        }
    }

    private func mark(_ symbol: String, fill: Color, ink: Color) -> some View {
        ZStack {
            Circle().fill(fill)
            if look == .assumed { Circle().stroke(ink, lineWidth: 2) }
            Image(systemName: symbol).font(.system(size: 12, weight: .bold)).foregroundStyle(ink)
        }
        .frame(width: 26, height: 26)
        .position(line.point(0.5))
    }
}

/// The distance of a run going down a line.
private struct Runner: View {
    let style: ConnectStyle
    let line: TreeLine
    let text: String
    let delay: Double
    @Environment(\.accessibilityReduceMotion) private var still

    var body: some View {
        if !still {
            TimelineView(.animation) { time in
                let turn = (time.date.timeIntervalSinceReferenceDate + delay) / 3
                Text(text).font(.system(size: 12, weight: .bold)).foregroundStyle(Color(RGB(0x111A24))).lineLimit(1).fixedSize()
                    .padding(.horizontal, 7).padding(.vertical, 5).background(style.gold, in: Capsule())
                    .position(line.point(CGFloat(turn - turn.rounded(.down))))
            }
        }
    }
}
