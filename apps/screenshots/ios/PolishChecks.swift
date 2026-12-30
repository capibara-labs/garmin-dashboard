import XCTest

/// Checks of the native polish that nothing but a real app run can show (docs/historial/PLAN_PULIDO.md P7). NOT part of the store screenshots.
/// Needs the disposable server (`.venv/bin/python -u -m apps.screenshots.server`, port 8001, log in `AHI_LOG`) and runs with
/// `xcodebuild test -only-testing:AhiLaLlevasUITests/PolishChecks` and test timeouts on. The page is read through the Debug-only probe
/// (`-AHI_PROBE_JS`, see `AppConfig.probeScript`): an accessibility element `probe:<result>` that lives in the page.
final class PolishChecks: XCTestCase {
    private let base = "http://localhost:8001"
    private let email = "alex@example.invalid"
    private var originalAppearance: XCUIDevice.Appearance = .unspecified

    override func setUp() {
        continueAfterFailure = false
        originalAppearance = XCUIDevice.shared.appearance
    }

    override func tearDown() {
        XCUIDevice.shared.appearance = originalAppearance == .unspecified ? .light : originalAppearance
    }

    // MARK: helpers

    @MainActor private func launch(path: String = "/#hoy", probe: String? = nil, extra: [String] = []) -> XCUIApplication {
        let app = XCUIApplication()
        app.launchArguments += extra
        app.launchArguments += ["-AHI_BASE_URL", base, "-AHI_START_PATH", path, "-AppleLanguages", "(en-US)", "-AppleLocale", "en_US"]
        if let probe { app.launchArguments += ["-AHI_PROBE_JS", Data(probe.utf8).base64EncodedString()] }
        app.launch()
        let alert = XCUIApplication(bundleIdentifier: "com.apple.springboard").alerts.firstMatch
        if alert.waitForExistence(timeout: 2) { alert.buttons.firstMatch.tap() }
        return app
    }

    private func lastCode() -> String? {
        guard let path = ProcessInfo.processInfo.environment["AHI_LOG"],
              let text = try? String(contentsOfFile: path, encoding: .utf8),
              let regex = try? NSRegularExpression(pattern: ": (\\d{6})\\b") else { return nil }
        let ns = text as NSString
        return regex.matches(in: text, range: NSRange(location: 0, length: ns.length)).last.map { ns.substring(with: $0.range(at: 1)) }
    }

    /// Signs in once (the session stays in the simulator's keychain) so later launches go straight to the web.
    @MainActor private func signInIfNeeded() throws {
        let app = launch()
        if app.buttons["entry.email"].waitForExistence(timeout: 8) {
            try signIn(app)
            let alert = XCUIApplication(bundleIdentifier: "com.apple.springboard").alerts.buttons.firstMatch
            if alert.waitForExistence(timeout: 6) { alert.tap() }   // it would swallow the next tap
            let noWatch = app.buttons["connect.no"]
            if noWatch.waitForExistence(timeout: 10) { noWatch.tap() }
            // A choice kept from an earlier sign-in opens the offer on the picture instead of the question.
            let later = app.buttons["watch.nowatch"]
            if later.exists { later.tap() }
        }
        XCTAssertTrue(app.webViews.firstMatch.waitForExistence(timeout: 20), "the web never showed")
        app.terminate()
    }

    /// From the entry screen, with the e-mail code.
    @MainActor private func signIn(_ app: XCUIApplication) throws {
        let emailButton = app.buttons["entry.email"]
        XCTAssertTrue(emailButton.waitForExistence(timeout: 20), "the entry screen never showed")
        app.acceptTerms()
        emailButton.tap()
        let field = app.textFields["entry.email.field"]
        XCTAssertTrue(field.waitForExistence(timeout: 5))
        field.tap()
        field.typeText(email)
        app.buttons["entry.send_code"].tap()
        let codeField = app.textFields["entry.code.field"]
        XCTAssertTrue(codeField.waitForExistence(timeout: 10))
        Thread.sleep(forTimeInterval: 1)
        codeField.tap()
        codeField.typeText(try XCTUnwrap(lastCode(), "no sign-in code in AHI_LOG"))
        app.buttons["entry.enter"].tap()
    }

    /// Every sign-in with nothing connected offers the watch again, and the diagnosis shows without a connection.
    @MainActor func testWatchIsOfferedAfterEverySignInAndDiagnosisAlwaysShows() throws {
        for round in 1...2 {
            let out = launch(path: "/salir")   // signed in: the page with the sign-out button; not signed in: the entry screen
            let leave = out.webViews.buttons.matching(NSPredicate(format: "label == 'Sign out'")).firstMatch
            if leave.waitForExistence(timeout: 10) { Thread.sleep(forTimeInterval: 1); leave.tap() }
        if !out.buttons["entry.email"].waitForExistence(timeout: 8), leave.exists { leave.tap() }   // a tap while it was still loading is lost
            XCTAssertTrue(out.buttons["entry.email"].waitForExistence(timeout: 20))
            out.terminate()
            // As if nothing had ever been picked, whatever an earlier test left: the offer shows with the phone's health first.
            let app = launch(extra: ["-sources.was_connected", "YES", "-watch.brand", "none", "-path.sources", ""])
            try signIn(app)
            // First sign-in of a fresh install: the offer waits until the system alerts dialog is answered.
            let deny = XCUIApplication(bundleIdentifier: "com.apple.springboard").alerts.buttons.firstMatch
            if deny.waitForExistence(timeout: 6) { deny.tap() }
            XCTAssertTrue(app.buttons["connect.no"].waitForExistence(timeout: 15), "no watch offer after sign-in \(round)")
            XCTAssertEqual(app.staticTexts["connect.title"].label, connectTitle)
            attach("watch-offer-\(round)")
            app.buttons["connect.no"].tap()
            app.terminate()
        }
        let app = launch(path: "/ajustes/inicio")
        let row = app.webViews.buttons.matching(NSPredicate(format: "label CONTAINS 'apps and watches'")).firstMatch
        XCTAssertTrue(row.waitForExistence(timeout: 20), "no watch row on the first settings screen")
        attach("settings-row")
        row.tap()
        openMore(app)
        XCTAssertTrue(app.buttons["check.run"].waitForExistence(timeout: 10))
        XCTAssertTrue(app.staticTexts["Not connected: your runs are not arriving."].exists)
        attach("diagnosis-not-connected")
    }

    /// Answers the system's Health sheet of `app`: everything on, allow.
    @MainActor private func allowHealth(_ app: XCUIApplication) {
        let all = app.descendants(matching: .any).matching(NSPredicate(format: "label == 'Turn On All'")).firstMatch
        guard all.waitForExistence(timeout: 15) else { return }   // already answered in an earlier run
        all.tap()
        app.buttons["Allow"].firstMatch.tap()
    }

    @MainActor private func testConnection(_ app: XCUIApplication, expect outcome: String) {
        let button = app.buttons["check.run"]
        reveal(button, in: app)
        button.tap()
        let line = app.staticTexts.matching(NSPredicate(format: "label == %@", outcome)).firstMatch
        XCTAssertTrue(line.waitForExistence(timeout: 30), "expected «\(outcome)»")
    }

    /// Scrolls until the element can be tapped.
    @MainActor private func reveal(_ element: XCUIElement, in app: XCUIApplication) {
        XCTAssertTrue(element.waitForExistence(timeout: 10), "\(element) is not on screen")
        // Toward the element only: a swipe down at the top would close the sheet.
        for _ in 0..<10 where !element.isHittable {
            if element.frame.midY > app.frame.midY { app.swipeUp() } else { app.swipeDown() }
        }
    }

    private var connectTitle: String { "Connect your phone’s health hub" }

    /// «Test my connection» is folded under «More options».
    @MainActor private func openMore(_ app: XCUIApplication) {
        reveal(app.buttons["connect.more"], in: app)
        app.buttons["connect.more"].tap()
    }

    /// The way out of the offer: its link, or the main button when that one already leaves.
    @MainActor private func leaveOffer(_ app: XCUIApplication) {
        XCTAssertTrue(app.staticTexts["connect.title"].waitForExistence(timeout: 15), "no watch offer after signing in")
        let ways = [app.buttons["connect.no"], app.buttons["connect.next"], app.buttons["watch.nowatch"], app.buttons["path.main"]]
        guard let way = ways.first(where: \.exists) else { return XCTFail("no way out of the offer") }
        reveal(way, in: app)
        way.tap()
    }

    /// The new screens, step by step, on a simulator with no workouts: the phone's health first, the question when nothing is
    /// found, a source that waits, «I ran», a second source and taking it off. The tree stays where it is in every case.
    @MainActor func testConnectPathStepByStep() throws {
        let app = try freshSignIn()
        let title = app.staticTexts["connect.title"]
        func expect(_ text: String) {
            let found = app.staticTexts.matching(NSPredicate(format: "identifier == 'connect.title' AND label == %@", text)).firstMatch
            XCTAssertTrue(found.waitForExistence(timeout: 30), "expected «\(text)», got «\(title.exists ? title.label : "nothing")»")
        }
        expect(connectTitle)
        XCTAssertTrue(app.buttons["connect.no"].exists)
        XCTAssertFalse(app.buttons["watch.strava"].exists, "asked before looking")
        attach("path-1-connect")
        reveal(app.buttons["path.main"], in: app)
        app.buttons["path.main"].tap()
        allowHealth(app)
        expect("What do you run with?")
        XCTAssertTrue(app.buttons["connect.health"].exists)
        attach("path-2-nothing")
        reveal(app.buttons["watch.strava"], in: app)
        app.buttons["watch.strava"].tap()
        expect("Connect Strava")
        XCTAssertTrue(app.staticTexts["path.steps"].exists)
        let trunk = app.descendants(matching: .any).matching(identifier: "path.trunk").firstMatch
        XCTAssertTrue(trunk.waitForExistence(timeout: 5))
        // Against the title, which scrolls with it.
        func drop() -> CGFloat { trunk.frame.minY - title.frame.minY }
        let top = drop()
        attach("path-3-steps")
        reveal(app.buttons["watch.did"], in: app)
        app.buttons["watch.did"].tap()
        expect("Done. All that’s left is to go for a run")
        XCTAssertEqual(drop(), top, accuracy: 1)
        attach("path-4-waiting")
        reveal(app.buttons["path.ran"], in: app)
        app.buttons["path.ran"].tap()
        expect("Your run from Strava isn’t showing")
        attach("path-5-ran")
        reveal(app.buttons["connect.add"], in: app)
        app.buttons["connect.add"].tap()
        reveal(app.buttons["watch.adidas"], in: app)
        app.buttons["watch.adidas"].tap()
        expect("Connect Adidas Running")
        XCTAssertTrue(app.buttons["source.strava"].exists && app.buttons["source.adidas"].exists)
        XCTAssertTrue(app.buttons["source.adidas"].isSelected)
        attach("path-6-two")
        openMore(app)
        reveal(app.buttons["connect.remove"], in: app)
        app.buttons["connect.remove"].tap()
        XCTAssertTrue(app.buttons["source.adidas"].waitForNonExistence(timeout: 10))
        reveal(app.buttons["connect.next"], in: app)
        app.buttons["connect.next"].tap()
        XCTAssertTrue(app.webViews.firstMatch.waitForExistence(timeout: 20))
        app.terminate()

        // From the settings row: straight on the tree, with «Test my connection» under «More options».
        let again = launch(path: "/ajustes/inicio")
        let row = again.webViews.buttons.matching(NSPredicate(format: "label CONTAINS 'apps and watches'")).firstMatch
        XCTAssertTrue(row.waitForExistence(timeout: 20))
        row.tap()
        XCTAssertTrue(again.buttons["source.strava"].waitForExistence(timeout: 10), "the tree lost what was added")
        openMore(again)
        reveal(again.buttons["check.run"], in: again)
        reveal(again.buttons["connect.disconnect"], in: again)
    }

    /// «Test my connection», link by link: not connected, connected without workouts, and a walk saved by a stand-in watch app
    /// (apps/screenshots/fake_watch, installed in the simulator before this test).
    @MainActor func testConnectionTestGoesLinkByLink() throws {
        let first = try freshSignIn()
        leaveOffer(first)
        first.terminate()
        let app = launch(path: "/ajustes/inicio")
        let row = app.webViews.buttons.matching(NSPredicate(format: "label CONTAINS 'apps and watches'")).firstMatch
        XCTAssertTrue(row.waitForExistence(timeout: 20))
        row.tap()
        openMore(app)
        testConnection(app, expect: "It is not working yet. Check what is marked with “!”.")
        attach("check-1-not-connected")
        app.swipeUp()
        reveal(app.buttons["connect.all"], in: app)
        app.buttons["connect.all"].tap()
        allowHealth(app)
        XCTAssertTrue(app.staticTexts.matching(NSPredicate(format: "label BEGINSWITH 'Connected to Apple Health'")).firstMatch.waitForExistence(timeout: 20))
        testConnection(app, expect: "It is not working yet. Check what is marked with “!”.")
        attach("check-2-no-workouts")
        let watch = XCUIApplication(bundleIdentifier: "com.garmin.connect.mobile")
        watch.launch()
        allowHealth(watch)
        XCTAssertTrue(watch.staticTexts["saved"].waitForExistence(timeout: 20), "the stand-in watch saved nothing")
        app.activate()
        Thread.sleep(forTimeInterval: 2)
        testConnection(app, expect: "Everything works! Your workouts arrive on their own.")
        attach("check-3-works")
        app.swipeUp(velocity: .fast)
        attach("check-4-below")
    }

    /// Signs out whatever session the simulator kept, signs in and answers the system alert.
    @MainActor private func freshSignIn() throws -> XCUIApplication {
        let out = launch(path: "/salir")
        if out.buttons["connect.no"].waitForExistence(timeout: 3) { out.buttons["connect.no"].tap() }   // a session kept from another install
        if out.buttons["connect.next"].exists { out.buttons["connect.next"].tap() }
        let leave = out.webViews.buttons.matching(NSPredicate(format: "label == 'Sign out'")).firstMatch
        if leave.waitForExistence(timeout: 10) { Thread.sleep(forTimeInterval: 1); leave.tap() }
        if !out.buttons["entry.email"].waitForExistence(timeout: 8), leave.exists { leave.tap() }   // a tap while it was still loading is lost
        XCTAssertTrue(out.buttons["entry.email"].waitForExistence(timeout: 20))
        out.terminate()
        let app = launch()
        try signIn(app)
        let deny = XCUIApplication(bundleIdentifier: "com.apple.springboard").alerts.buttons.firstMatch
        if deny.waitForExistence(timeout: 6) { deny.tap() }
        return app
    }

    private func demo(_ path: String) throws {
        let answer = try String(contentsOf: XCTUnwrap(URL(string: base + path)), encoding: .utf8)
        XCTAssertTrue(answer.contains("ok"), answer)
    }

    /// Someone who still uses the old GitHub connection: signs in, gets the offer, and once the app sees the watch a dialog
    /// disconnects the old way.
    @MainActor func testOldWayPersonConnectsTheWatchAndLeavesGitHub() throws {
        try demo("/_demo/old-way")
        var app = try freshSignIn()
        XCTAssertTrue(app.staticTexts["connect.title"].waitForExistence(timeout: 15), "no watch offer after signing in")
        attach("old-way-1-offer")
        leaveOffer(app)
        // Not connected yet: Hoy keeps asking.
        XCTAssertTrue(app.webViews.buttons["Connect my watch"].waitForExistence(timeout: 20), "no card for the old way")
        attach("old-way-2-card")
        app.terminate()

        try demo("/_demo/watch-seen")
        app = launch()
        let yes = app.webViews.buttons["Yes, disconnect GitHub"]
        XCTAssertTrue(yes.waitForExistence(timeout: 20), "no dialog once the watch is seen")
        attach("old-way-3-dialog")
        yes.tap()
        XCTAssertTrue(app.webViews.staticTexts["How to delete your GitHub copy"].waitForExistence(timeout: 20))
        attach("old-way-4-delete")
        app.terminate()

        // The next launch opens «GitHub is disconnected» over the page: snooze it, or it covers what the following checks read.
        app = launch()
        XCTAssertTrue(app.webViews.staticTexts["GitHub is disconnected"].waitForExistence(timeout: 20))
        app.webViews.buttons["Not now"].firstMatch.tap()
        Thread.sleep(forTimeInterval: 2)
        app.terminate()
    }

    private func probeElement(_ app: XCUIApplication) -> XCUIElement {
        app.webViews.firstMatch.descendants(matching: .any).matching(NSPredicate(format: "label BEGINSWITH 'probe:'")).firstMatch
    }

    /// The probe's current text (without the `probe:` prefix), or fails after `timeout`.
    @MainActor private func probeValue(_ app: XCUIApplication, containing part: String = "", timeout: TimeInterval = 25) throws -> String {
        let deadline = Date().addingTimeInterval(timeout)
        while Date() < deadline {
            let element = probeElement(app)
            if element.exists {
                let label = element.label
                if label.hasPrefix("probe:"), (part.isEmpty || label.dropFirst(6).contains(part)) { return String(label.dropFirst(6)) }
            }
            Thread.sleep(forTimeInterval: 0.3)
        }
        XCTFail("probe never showed '\(part)' (last: \(probeElement(app).exists ? probeElement(app).label : "none"))")
        return ""
    }

    private func attach(_ name: String, _ shot: XCUIScreenshot = XCUIScreen.main.screenshot()) {
        let a = XCTAttachment(screenshot: shot)
        a.name = name
        a.lifetime = .keepAlways
        add(a)
        if let dir = ProcessInfo.processInfo.environment["AHI_SHOTS"] {
            try? shot.pngRepresentation.write(to: URL(fileURLWithPath: dir).appendingPathComponent("\(name).png"))
        }
    }

    /// Share of sampled pixels that are almost pure white / almost pure black.
    private func flatShare(_ shot: XCUIScreenshot) -> (white: Double, black: Double) {
        guard let cg = shot.image.cgImage, let data = cg.dataProvider?.data, let bytes = CFDataGetBytePtr(data) else { return (0, 0) }
        let bpp = cg.bitsPerPixel / 8
        var white = 0, black = 0, total = 0
        for yi in stride(from: cg.height / 10, to: cg.height * 9 / 10, by: max(1, cg.height / 40)) {
            for xi in stride(from: 0, to: cg.width, by: max(1, cg.width / 20)) {
                let o = yi * cg.bytesPerRow + xi * bpp
                let (r, g, b) = (Int(bytes[o]), Int(bytes[o + 1]), Int(bytes[o + 2]))
                total += 1
                if r > 0xF6 && g > 0xF6 && b > 0xF6 { white += 1 }
                if r < 0x06 && g < 0x06 && b < 0x06 { black += 1 }
            }
        }
        return (Double(white) / Double(max(total, 1)), Double(black) / Double(max(total, 1)))
    }

    // MARK: (1) launch: no white or black flash

    @MainActor private func launchFrames(_ appearance: XCUIDevice.Appearance, label: String) throws {
        XCUIDevice.shared.appearance = appearance
        Thread.sleep(forTimeInterval: 1)
        var frames: [(Double, XCUIScreenshot)] = []
        let start = Date()
        let lock = NSLock()
        var capturing = true
        let worker = Thread {
            while true {
                lock.lock(); let go = capturing; lock.unlock()
                if !go { break }
                let shot = XCUIScreen.main.screenshot()
                lock.lock(); frames.append((Date().timeIntervalSince(start), shot)); lock.unlock()
            }
        }
        worker.start()
        let app = launch(path: "/#hoy", probe: "return 'x'")
        XCTAssertTrue(app.webViews.firstMatch.waitForExistence(timeout: 20))
        _ = try probeValue(app, timeout: 20)   // the page has painted
        Thread.sleep(forTimeInterval: 0.5)
        lock.lock(); capturing = false; let taken = frames; lock.unlock()
        var worst = (white: 0.0, black: 0.0)
        for (i, frame) in taken.enumerated() {
            let share = flatShare(frame.1)
            worst = (max(worst.white, share.white), max(worst.black, share.black))
            if i % 3 == 0 || i == taken.count - 1 { attach("launch-\(label)-\(String(format: "%02d", i))-\(Int(frame.0 * 1000))ms", frame.1) }
            print("POLISH launch-\(label) frame \(i) t=\(Int(frame.0 * 1000))ms white=\(Int(share.white * 100))% black=\(Int(share.black * 100))%")
        }
        print("POLISH launch-\(label) frames=\(taken.count) worstWhite=\(Int(worst.white * 100))% worstBlack=\(Int(worst.black * 100))%")
        // The light Arena page is cream, never pure white; the dark page is navy, never pure black: a flat white (dark phone) or flat black
        // (light phone) frame would be the flash this check looks for.
        if appearance == .dark { XCTAssertLessThan(worst.white, 0.6, "a white frame during a dark launch") }
        if appearance == .light { XCTAssertLessThan(worst.black, 0.6, "a black frame during a light launch") }
        app.terminate()
    }

    @MainActor func testSetupSignIn() throws { try signInIfNeeded() }

    @MainActor func testLaunchLight() throws { try launchFrames(.light, label: "light") }

    @MainActor func testLaunchDark() throws { try launchFrames(.dark, label: "dark") }

    // MARK: (2) pull to refresh does not reload the page

    @MainActor func testPullToRefreshKeepsThePage() throws {
        XCUIDevice.shared.appearance = .light
        try signInIfNeeded()
        let spy = """
        if (!window.__espia) { window.__espia = []; const o = window.avisarAccion; window.avisarAccion = (t, m) => { window.__espia.push((m ? 'MAL:' : 'OK:') + t); return o(t, m); }; }
        return 'marker|' + window.__espia.join(',');
        """
        let app = launch(path: "/#hoy", probe: spy)
        _ = try probeValue(app, containing: "marker")
        attach("pull-0-before")
        let web = app.webViews.firstMatch
        func hits(_ needle: String) -> Int {
            guard let path = ProcessInfo.processInfo.environment["AHI_LOG"], let text = try? String(contentsOfFile: path, encoding: .utf8) else { return 0 }
            return text.components(separatedBy: needle).count - 1
        }
        let dataBefore = hits("GET /data.json"), shellBefore = hits("\"GET / HTTP")
        web.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.18))
            .press(forDuration: 0.1, thenDragTo: web.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.7)),
                   withVelocity: .slow, thenHoldForDuration: 0.6)
        attach("pull-1a-released")
        let notice = web.descendants(matching: .any).matching(NSPredicate(format: "label CONTAINS[c] 'Updated' OR label CONTAINS[c] 'up to date' OR label CONTAINS[c] 'Actualizado' OR label CONTAINS[c] 'al día'")).firstMatch
        _ = notice.waitForExistence(timeout: 3)
        let seen = try probeValue(app, containing: "OK:", timeout: 8)
        let sawNotice = seen.contains("OK:")
        print("POLISH pull notices: \(seen)")
        attach("pull-1-after-gesture")
        Thread.sleep(forTimeInterval: 2)
        // The marker was injected before the gesture: it only survives if the page was refreshed in place instead of reloaded.
        let after = try probeValue(app, containing: "marker", timeout: 5)
        XCTAssertTrue(after.hasPrefix("marker"), "the page was reloaded by the pull")
        let dataAfter = hits("GET /data.json"), shellAfter = hits("\"GET / HTTP")
        print("POLISH pull marker survived=true updatedNotice=\(sawNotice) data.json requests +\(dataAfter - dataBefore) page shell requests +\(shellAfter - shellBefore)")
        attach("pull-2-settled")
        XCTAssertTrue(sawNotice, "no «Updated» / «You're up to date» notice after the refresh")
        app.terminate()
    }

    // MARK: (3) a collapsible row opens and closes on tap, never left half-open

    @MainActor func testDetailsRowOpensAndCloses() throws {
        XCUIDevice.shared.appearance = .light
        try signInIfNeeded()
        let script = """
        const d = document.querySelector('#vista-hoy details.fila-ses') || document.querySelector('#vista-plan details.fila-ses');
        if (!d) return 'none';
        const s = d.querySelector('summary');
        if (!window.__centrado) { window.__centrado = true; s.scrollIntoView({ block: 'center' }); }
        const r = s.getBoundingClientRect();
        return [d.open, Math.round(d.getBoundingClientRect().height), Math.round(r.left + r.width / 2), Math.round(r.top + r.height / 2)].join('|');
        """
        let app = launch(path: "/#hoy", probe: script)
        var state = try probeValue(app, timeout: 25)
        XCTAssertNotEqual(state, "none", "no collapsible row in Hoy")
        func parts(_ s: String) -> (open: Bool, height: Int, x: CGFloat, y: CGFloat) {
            let p = s.split(separator: "|").map(String.init)
            return (p[0] == "true", Int(p[1]) ?? 0, CGFloat(Double(p[2]) ?? 0), CGFloat(Double(p[3]) ?? 0))
        }
        Thread.sleep(forTimeInterval: 1)
        state = try probeValue(app, timeout: 5)
        let closed = parts(state)
        XCTAssertFalse(closed.open, "rows are closed by default")
        attach("details-0-closed")
        let web = app.webViews.firstMatch
        func tapSummary(_ p: (open: Bool, height: Int, x: CGFloat, y: CGFloat)) {
            web.coordinate(withNormalizedOffset: .zero).withOffset(CGVector(dx: p.x, dy: p.y)).tap()
        }
        tapSummary(closed)
        Thread.sleep(forTimeInterval: 0.18)
        attach("details-1-mid-open")
        Thread.sleep(forTimeInterval: 1.2)
        let opened = parts(try probeValue(app, timeout: 5))
        attach("details-2-open")
        XCTAssertTrue(opened.open, "the tap did not open the row")
        XCTAssertGreaterThan(opened.height, closed.height + 20, "open row did not grow (half-open?)")
        tapSummary(opened)
        Thread.sleep(forTimeInterval: 1.5)
        let again = parts(try probeValue(app, timeout: 5))
        attach("details-3-closed-again")
        XCTAssertFalse(again.open, "the second tap did not close the row")
        XCTAssertEqual(again.height, closed.height, accuracy: 2, "closed row is not back to its closed height (half-closed?)")
        print("POLISH details closed=\(closed.height) open=\(opened.height) closedAgain=\(again.height)")
        app.terminate()
    }

    // MARK: (4) the theme chosen by hand survives a relaunch under the opposite system appearance

    @MainActor private func themeRoundTrip(system: XCUIDevice.Appearance, expect: String) throws {
        XCUIDevice.shared.appearance = system
        try signInIfNeeded()
        let probe = "return document.documentElement.getAttribute('data-theme') + '|' + localStorage.getItem('tema')"
        var app = launch(path: "/#hoy", probe: probe)
        let before = try probeValue(app)
        print("POLISH theme system=\(system == .dark ? "dark" : "light") first launch: \(before)")
        func tapSun() throws {
            let menu = app.webViews.buttons["Menu"]   // the theme row is the first line of the header menu
            XCTAssertTrue(menu.waitForExistence(timeout: 10), "no menu button")
            menu.tap()
            let button = app.webViews.firstMatch.descendants(matching: .any)
                .matching(NSPredicate(format: "label BEGINSWITH 'Switch to' OR label BEGINSWITH 'Cambiar a tema'")).firstMatch
            XCTAssertTrue(button.waitForExistence(timeout: 10), "no theme button")
            button.tap()
            Thread.sleep(forTimeInterval: 1.2)
        }
        // Always a real hand-picked choice that differs from the system: when the saved theme already is `expect`, toggle twice.
        if before.hasPrefix(expect) { try tapSun() }
        try tapSun()
        _ = try probeValue(app, containing: "|\(expect)", timeout: 10)
        Thread.sleep(forTimeInterval: 1)
        attach("theme-\(expect)-chosen-\(system == .dark ? "systemdark" : "systemlight")")
        app.terminate()
        Thread.sleep(forTimeInterval: 1)
        app = launch(path: "/#hoy", probe: probe)
        let after = try probeValue(app)
        Thread.sleep(forTimeInterval: 1.5)
        attach("theme-\(expect)-relaunch-\(system == .dark ? "systemdark" : "systemlight")")
        print("POLISH theme relaunch under system=\(system == .dark ? "dark" : "light"): \(after)")
        XCTAssertEqual(after, "\(expect)|\(expect)", "the hand-picked theme did not survive the relaunch")
        // Put the choice back so the next run starts from «follow the system».
        app.terminate()
    }

    @MainActor func testThemeChosenOnDarkPhone() throws { try themeRoundTrip(system: .dark, expect: "light") }

    @MainActor func testThemeChosenOnLightPhone() throws { try themeRoundTrip(system: .light, expect: "dark") }

    // MARK: (5) AhiApp.vibra can be called without a JS error

    @MainActor func testHapticsBridgeCallsWork() throws {
        XCUIDevice.shared.appearance = .light
        try signInIfNeeded()
        let script = """
        if (!window.AhiApp || typeof window.AhiApp.vibra !== 'function') return 'no-bridge';
        for (const k of ['toque', 'listo', 'festejo', 'otra']) window.AhiApp.vibra(k);
        vibrarApp('toque');
        return 'vibra-ok';
        """
        let app = launch(path: "/#hoy", probe: script)
        let result = try probeValue(app)
        print("POLISH haptics: \(result)")
        XCTAssertEqual(result, "vibra-ok")
        app.terminate()
    }
}
