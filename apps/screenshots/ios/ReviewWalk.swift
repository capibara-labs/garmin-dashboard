import XCTest

/// Rehearsal of the screen recording App Review asks for (guideline 1.2), by taps, in Spanish. NOT part of the store screenshots.
/// Needs `python -m apps.screenshots.review_server` and a signed-out app, e.g. a new simulator set to es-MX.
final class ReviewWalk: XCTestCase {
    override func setUp() {
        continueAfterFailure = false
    }

    @MainActor func testReviewWalk() throws {
        let app = XCUIApplication()
        app.launchArguments += ["-AHI_BASE_URL", "http://localhost:8001", "-AppleLanguages", "(es-MX)", "-AppleLocale", "es_MX"]
        app.launch()
        let email = app.buttons["entry.email"]
        XCTAssertTrue(email.waitForExistence(timeout: 30), "the app must start signed out")

        app.buttons["entry.terms.rules"].tap()
        let close = app.buttons.matching(NSPredicate(format: "label IN {'OK', 'Done', 'Close', 'Listo', 'Cerrar'}")).firstMatch
        XCTAssertTrue(close.waitForExistence(timeout: 10))
        Thread.sleep(forTimeInterval: 3)
        note("rules", app)
        close.tap()

        XCTAssertTrue(email.waitForExistence(timeout: 5))
        email.tap()
        XCTAssertTrue(app.staticTexts["entry.terms.missing"].waitForExistence(timeout: 3))
        note("missing-tick", app)
        app.buttons["entry.terms"].tap()
        email.tap()
        let field = app.textFields["entry.email.field"]
        XCTAssertTrue(field.waitForExistence(timeout: 5))
        field.tap()
        field.typeText("revisor@revisor.test")
        app.buttons["entry.send_code"].tap()
        let code = app.textFields["entry.code.field"]
        XCTAssertTrue(code.waitForExistence(timeout: 10))
        code.tap()
        code.typeText("246810")
        app.buttons["entry.enter"].tap()

        // Whatever the app and the site ask on the way in.
        let system = XCUIApplication(bundleIdentifier: "com.apple.springboard").alerts.firstMatch
        if system.waitForExistence(timeout: 6) { note("system-alert", system); system.buttons.firstMatch.tap() }
        let noWatch = app.buttons["connect.no"]
        if noWatch.waitForExistence(timeout: 8) { note("watch-offer", app); noWatch.tap() }
        // A choice kept from an earlier sign-in opens the offer on the picture instead of the question.
        let later = app.buttons["watch.nowatch"]
        if later.exists { later.tap() }
        let web = app.webViews.firstMatch
        XCTAssertTrue(web.waitForExistence(timeout: 20))
        let shown = Date()
        let chats = web.links.matching(NSPredicate(format: "label BEGINSWITH 'Chats'")).firstMatch
        let drawn = chats.waitForExistence(timeout: 60)   // a simulator that was just created draws the first page slowly
        print("FIRST PAGE after \(Date().timeIntervalSince(shown)) s")
        note("first-web-screen", app)
        XCTAssertTrue(drawn, "no Chats tab")
        Thread.sleep(forTimeInterval: 3)
        chats.tap()
        Thread.sleep(forTimeInterval: 3)
        note("chats", app)
        let group = web.descendants(matching: .any).matching(NSPredicate(format: "label CONTAINS 'Demo Runners'")).firstMatch
        XCTAssertTrue(group.waitForExistence(timeout: 10), "no group chat")
        group.tap()
        Thread.sleep(forTimeInterval: 3)

        // Report a message of Ana.
        let ana = web.staticTexts.matching(NSPredicate(format: "label CONTAINS 'Who is running today'")).firstMatch
        XCTAssertTrue(ana.waitForExistence(timeout: 10), "Ana's message is not on screen")
        Thread.sleep(forTimeInterval: 2)
        note("chat", app)
        reveal(ana, in: web)
        ana.press(forDuration: 1.2)
        Thread.sleep(forTimeInterval: 1)
        note("menu-ana", app)
        tap(web, ["Report", "Reportar"])
        note("report-dialog", app)
        tap(web, ["Offensive", "Ofensivo"])
        tap(web, ["Report", "Reportar"])
        tap(web, ["Done", "Listo"])
        XCTAssertTrue(ana.waitForNonExistence(timeout: 5), "the reported message is still there")
        note("after-report", app)

        // Block Beto.
        let beto = web.staticTexts.matching(NSPredicate(format: "label CONTAINS 'An easy 30 minutes'")).firstMatch
        XCTAssertTrue(beto.waitForExistence(timeout: 5))
        reveal(beto, in: web)
        beto.press(forDuration: 1.2)
        Thread.sleep(forTimeInterval: 1)
        note("menu-beto", app)
        tap(web, ["Block", "Bloquear"])
        note("block-dialog", app)
        tap(web, ["Block", "Bloquear"])
        tap(web, ["Done", "Listo"])
        XCTAssertTrue(beto.waitForNonExistence(timeout: 5), "the blocked person's message is still there")
        note("after-block", app)

        // What reached the admin's queue.
        let data = try Data(contentsOf: try XCTUnwrap(URL(string: "http://localhost:8001/_demo/reports")))
        let rows = try XCTUnwrap(JSONSerialization.jsonObject(with: data) as? [[String: Any]])
        print("REPORTS \(String(data: data, encoding: .utf8) ?? "")")
        XCTAssertTrue(rows.contains { $0["kind"] as? String == "chat_mensaje" })
        XCTAssertTrue(rows.contains { $0["kind"] as? String == "bloqueo" && $0["message"] is Int })
    }

    /// The last element with one of these labels that can be tapped: the dialog on top repeats words of what is under it.
    @MainActor private func tap(_ web: XCUIElement, _ labels: [String]) {
        let query = web.descendants(matching: .any).matching(NSPredicate(format: "label IN %@", labels))
        XCTAssertTrue(query.firstMatch.waitForExistence(timeout: 5), "nothing labelled \(labels)")
        Thread.sleep(forTimeInterval: 0.5)
        guard let target = query.allElementsBoundByIndex.last(where: { $0.isHittable }) else { return XCTFail("\(labels) not hittable") }
        print("TAP \(target.label)")
        target.tap()
        Thread.sleep(forTimeInterval: 1)
    }

    /// Scrolls the chat until the message can be pressed.
    @MainActor private func reveal(_ element: XCUIElement, in web: XCUIElement) {
        for _ in 0..<5 where !element.isHittable { web.swipeDown() }
        XCTAssertTrue(element.isHittable, "cannot reach \(element.label)")
    }

    @MainActor private func note(_ name: String, _ element: XCUIElement) {
        let attachment = XCTAttachment(screenshot: XCUIScreen.main.screenshot())
        attachment.name = name
        attachment.lifetime = .keepAlways
        add(attachment)
        print("STEP \(name)\n\(element.debugDescription)")
    }
}
