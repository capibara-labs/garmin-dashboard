import SwiftUI
import AhiCore

/// «More options»: the status with «Test my connection», the permission checklist, the app's own steps, help and «Disconnect».
struct ConnectOptionsView: View {
    let style: ConnectStyle
    @ObservedObject var model: ConnectViewModel
    @State private var helpOpen = false
    @State private var stepsOpen = false

    private var p: UIPalette { style.p }

    var body: some View {
        VStack(alignment: .leading, spacing: 16) {
            status
            checklist
            if let source = model.source, source.canConnect, source.needsOwnApp {
                style.card {
                    style.fold(style.tr("path.see_steps", style.appName(source)), open: stepsOpen, color: p.ink, id: "connect.steps") {
                        stepsOpen.toggle()
                    }
                    if stepsOpen {
                        Text(style.tr("watch.\(source.rawValue).steps")).font(.subheadline).lineSpacing(3).foregroundStyle(p.ink)
                            .fixedSize(horizontal: false, vertical: true)
                    }
                }
            }
            help
            if model.canRemove { removeBlock }
            if model.connected { disconnectBlock }
        }
    }

    /// The permission checklist: the same before and after connecting.
    @ViewBuilder private var checklist: some View {
        style.body2(style.tr("connect.lead"))
        VStack(spacing: 8) {
            allButton
            style.note(style.tr("connect.all.hint")).frame(maxWidth: .infinity)
        }
        if model.connectFailed { Text(style.tr("connect.fail")).font(.subheadline).foregroundStyle(p.error) }
        VStack(spacing: 0) {
            ForEach(PermissionRow.allCases, id: \.self) { row in
                Rectangle().fill(p.ink2.opacity(0.2)).frame(height: 1)
                permissionRow(row)
            }
        }
        style.note(style.tr("connect.reads.only"))
        style.note(style.tr("connect.foot")).frame(maxWidth: .infinity)
    }

    private var allButton: some View {
        let action = PermissionChecklist.primaryAction(asked: model.asked, connected: model.connected)
        let title = model.busy ? style.tr("connect.connecting")
            : style.tr(action == .grantAll ? "connect.all" : action == .connect ? "connect.connect" : "connect.all.done")
        let off = model.busy || action == .allGiven
        return Button { model.grant(PermissionChecklist.missing(asked: model.asked)) } label: {
            Text(title).font(.system(size: 16, weight: .semibold)).foregroundStyle(off ? p.ink2 : p.onAccent)
                .lineLimit(1).minimumScaleFactor(0.8)
                .frame(maxWidth: .infinity, minHeight: 52).background(off ? p.surface : p.accent, in: RoundedRectangle(cornerRadius: 12))
        }.disabled(off).accessibilityIdentifier("connect.all")
    }

    /// Fixed height in every state: two lines are reserved for the explanation or the result, and the button keeps its place.
    private func permissionRow(_ row: PermissionRow) -> some View {
        let state = PermissionChecklist.rowState(row, asked: model.asked.contains(row), read: model.read)
        return HStack(spacing: 10) {
            mark(state)
            VStack(alignment: .leading, spacing: 2) {
                Text(style.tr("connect.perms.\(row.rawValue)")).font(.system(size: 16, weight: .semibold)).foregroundStyle(p.ink).lineLimit(1)
                Text(detail(row, state)).font(.system(size: 13)).foregroundStyle(state.isFound ? p.accent : p.ink2)
                    .lineLimit(2, reservesSpace: true).minimumScaleFactor(0.85)
            }
            .frame(maxWidth: .infinity, alignment: .leading)
            rowButton(row, state)
        }
        .padding(.vertical, 12)
        .accessibilityIdentifier("connect.row.\(row.rawValue)")
    }

    private func mark(_ state: RowState) -> some View {
        ZStack {
            if state.isFound {
                Circle().fill(p.accent)
                Image(systemName: "checkmark").font(.system(size: 14, weight: .bold)).foregroundStyle(p.onAccent)
            } else {
                Circle().stroke(p.ink2, lineWidth: 2)
                if state == .noData || state == .notShared { Rectangle().fill(p.ink2).frame(width: 12, height: 2) }
            }
        }
        .frame(width: 28, height: 28)
    }

    /// «Give permission» while not asked, «Check in Health» when asked and nothing arrived; otherwise an empty slot.
    private func rowButton(_ row: PermissionRow, _ state: RowState) -> some View {
        let review = state == .noData || state == .notShared
        return Button {
            if review { openHealth() } else { model.grant([row]) }
        } label: {
            Text(style.tr(review ? "connect.row.review" : "connect.row.give")).font(.system(size: 13, weight: .semibold))
                .foregroundStyle(p.accent).multilineTextAlignment(.center).lineLimit(2).minimumScaleFactor(0.85)
                .padding(.horizontal, 6).frame(width: 100, height: 44)
                .overlay(RoundedRectangle(cornerRadius: 10).stroke(p.accent, lineWidth: 1))
        }
        .opacity(review || state == .notAsked ? 1 : 0)
        .disabled(model.busy || !(review || state == .notAsked))
        .accessibilityHidden(!(review || state == .notAsked))
        .accessibilityIdentifier("connect.row.\(row.rawValue).button")
    }

    private func detail(_ row: PermissionRow, _ state: RowState) -> String {
        switch state {
        case .notAsked: return style.tr("connect.why.\(row.rawValue)")
        case .reading: return style.tr("connect.result.reading")
        case .noData: return style.tr("connect.result.none")
        case .notShared: return style.tr("connect.result.notshared")
        case .foundResting(let days): return counted("connect.result.resting", days)
        case .found(let n, let total):
            if let total { return String(format: style.tr(total == 1 ? "connect.result.heart.one" : "connect.result.heart"), n, total) }
            return counted("connect.result.\(row.rawValue)", n)
        }
    }

    private func counted(_ key: String, _ n: Int) -> String { n == 1 ? style.tr(key + ".one") : String(format: style.tr(key), n) }

    @ViewBuilder private var status: some View {
        style.card {
            Text(style.tr("connect.status.title")).font(.system(size: 18, weight: .semibold)).foregroundStyle(p.accent)
            if let at = model.connectedAt {
                style.body2(String(format: style.tr("connect.since"), at.formatted(date: .abbreviated, time: .omitted)))
            }
            if model.connected { lastSync } else { warning(style.tr("connect.off")) }
            connectionTest
        }
    }

    @ViewBuilder private var lastSync: some View {
        style.body2(model.lastSuccess.map { String(format: style.tr("connect.last"), agoText(ConnectModel.ago(now: Date(), then: $0))) } ?? style.tr("connect.last.never"))
        if let kind = ConnectModel.errorKind(model.lastError) {
            Text(String(format: style.tr("connect.error"), errorText(kind))).font(.system(size: 15)).foregroundStyle(p.error)
        }
    }

    @ViewBuilder private var removeBlock: some View {
        Button { model.remove() } label: {
            Text(style.tr("path.remove")).foregroundStyle(p.ink).frame(maxWidth: .infinity, minHeight: 48)
                .overlay(RoundedRectangle(cornerRadius: 10).stroke(p.ink2, lineWidth: 1))
        }.accessibilityIdentifier("connect.remove")
        Text(style.tr("path.remove_note")).font(.system(size: 13)).foregroundStyle(p.ink2)
    }

    @ViewBuilder private var disconnectBlock: some View {
        Button { model.disconnect() } label: {
            Text(style.tr("connect.disconnect")).foregroundStyle(p.ink).frame(maxWidth: .infinity, minHeight: 48)
                .overlay(RoundedRectangle(cornerRadius: 10).stroke(p.ink2, lineWidth: 1))
        }.accessibilityIdentifier("connect.disconnect")
        Text(style.tr("connect.disconnect.note")).font(.system(size: 13)).foregroundStyle(p.ink2)
    }

    /// «Test my connection»: the four links are always on screen, with the same height before, during and after the test.
    @ViewBuilder private var connectionTest: some View {
        Text(style.tr(model.checking ? "check.running.text" : model.result.map { "check.\($0.outcome)" } ?? "check.intro"))
            .font(.system(size: 16, weight: .semibold)).foregroundStyle(p.ink).lineLimit(3, reservesSpace: true).minimumScaleFactor(0.85)
            .accessibilityIdentifier("check.outcome")
        VStack(alignment: .leading, spacing: 0) {
            ForEach(CheckStep.allCases, id: \.self) { step in
                Rectangle().fill(p.ink2.opacity(0.2)).frame(height: 1)
                checkRow(step)
            }
        }
        Button { model.check() } label: {
            Text(style.tr(model.checking ? "check.running" : model.result == nil ? "check.run" : "check.again"))
                .font(.system(size: 16, weight: .semibold)).foregroundStyle(p.onAccent)
                .frame(maxWidth: .infinity, minHeight: 52).background(p.accent, in: RoundedRectangle(cornerRadius: 12))
        }.disabled(model.checking).accessibilityIdentifier("check.run")
    }

    private func checkRow(_ step: CheckStep) -> some View {
        let mark = model.checking ? nil : model.result?.marks[step]
        return HStack(alignment: .top, spacing: 10) {
            ZStack {
                if mark == .ok {
                    Circle().fill(p.accent)
                    Image(systemName: "checkmark").font(.system(size: 14, weight: .bold)).foregroundStyle(p.onAccent)
                } else if mark == .missing {
                    Circle().fill(p.error)
                    Text("!").font(.system(size: 17, weight: .bold)).foregroundStyle(p.surface)
                } else {
                    Circle().stroke(p.ink2, lineWidth: 2)
                    if mark == .waiting { Text("…").font(.system(size: 15, weight: .bold)).foregroundStyle(p.ink2).offset(y: -3) }
                }
            }
            .frame(width: 28, height: 28).accessibilityHidden(true)
            VStack(alignment: .leading, spacing: 2) {
                Text(style.tr("check.\(step.rawValue)")).font(.system(size: 16, weight: .semibold)).foregroundStyle(p.ink)
                Text(checkDetail(step, mark)).font(.system(size: 13)).foregroundStyle(mark == .ok ? p.accent : mark == .missing ? p.error : p.ink2)
                    .lineLimit(3, reservesSpace: true).minimumScaleFactor(0.85)
            }
            .frame(maxWidth: .infinity, alignment: .leading)
        }
        .padding(.vertical, 10)
        .accessibilityElement(children: .combine)
        .accessibilityIdentifier("check.\(step.rawValue)")
    }

    private func checkDetail(_ step: CheckStep, _ mark: CheckMark?) -> String {
        guard let result = model.result, let mark else { return style.tr(model.checking ? "check.running" : "check.untested") }
        if mark == .blocked { return style.tr("check.blocked") }
        switch step {
        case .connected: return style.tr(mark == .ok ? "check.connected.ok" : "check.connected.missing")
        case .watch:
            if result.lastWithoutDistance { return style.tr("check.watch.nodistance") }
            if let app = result.lastApp, let date = result.lastDate {
                return String(format: style.tr("check.watch.ok"), names([app]), date.formatted(date: .abbreviated, time: .shortened))
            }
            if case .otherApps(let apps) = result.verdict { return String(format: style.tr("watch.otherapps.settings"), names(apps)) }
            return style.tr("check.watch.missing")
        case .server:
            switch result.server {
            case .ok: return style.tr("check.server.ok")
            case .offline: return style.tr("check.server.offline")
            case .rejected: return style.tr("check.server.rejected")
            case .down, nil: return style.tr("check.server.down")
            }
        case .arrived: return mark == .ok ? String(format: style.tr("check.arrived.ok"), names(result.arrivedApps)) : style.tr("check.arrived.waiting")
        }
    }

    private func names(_ apps: [String]) -> String {
        var seen = Set<String>()
        return apps.map(ConnectModel.appLabel).filter { seen.insert($0).inserted }.joined(separator: ", ")
    }

    private func warning(_ text: String) -> some View {
        Text(text).font(.system(size: 15, weight: .semibold)).foregroundStyle(p.ink).fixedSize(horizontal: false, vertical: true)
    }

    /// «Your workouts do not show up?»: closed by default.
    @ViewBuilder private var help: some View {
        style.card {
            Button { helpOpen.toggle() } label: {
                HStack {
                    Text(style.tr("connect.help.title")).font(.system(size: 16, weight: .semibold)).foregroundStyle(p.ink)
                    Spacer()
                    Text(helpOpen ? "−" : "+").font(.system(size: 18)).foregroundStyle(p.accent)
                }
            }
            if helpOpen {
                style.body2(style.tr("connect.help.apple"))
            }
        }
    }

    private func agoText(_ a: Ago) -> String {
        switch a.unit {
        case .now: return style.tr("connect.ago.now")
        case .minutes: return String(format: style.tr("connect.ago.min"), a.n)
        case .hours: return String(format: style.tr("connect.ago.h"), a.n)
        case .days: return String(format: style.tr("connect.ago.d"), a.n)
        }
    }

    private func errorText(_ k: ConnectErrorKind) -> String {
        switch k {
        case .noPermission: return style.tr("connect.err.permission")
        case .health: return style.tr("connect.err.health")
        case .network: return style.tr("connect.err.network")
        case .session: return style.tr("connect.err.session")
        case .limit: return style.tr("connect.err.limit")
        case .server: return style.tr("connect.err.server")
        case .rejected: return style.tr("connect.err.rejected")
        case .other: return style.tr("connect.err.other")
        }
    }

    /// The Health app (its permissions live in Sharing > Apps); this app's settings page if the Health link is refused.
    private func openHealth() { model.openHealth() }
}
