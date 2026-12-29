import XCTest

/// The terms gate of the entry screen (App Store guideline 1.2). NOT part of the store screenshots. Needs the disposable server
/// (port 8001) and a signed-out app, e.g. a new simulator:
/// `xcodebuild test -only-testing:AhiLaLlevasUITests/EntryChecks`.
final class EntryChecks: XCTestCase {
    override func setUp() {
        continueAfterFailure = false
    }

    @MainActor func testNothingStartsBeforeTheTermsAreTicked() {
        let app = XCUIApplication()
        app.launchArguments += ["-AHI_BASE_URL", "http://localhost:8001", "-AppleLanguages", "(en-US)", "-AppleLocale", "en_US"]
        app.launch()
        let email = app.buttons["entry.email"]
        XCTAssertTrue(email.waitForExistence(timeout: 20), "the entry screen never showed (is the app signed out?)")
        let box = app.buttons["entry.terms"]
        XCTAssertFalse(box.isSelected)
        XCTAssertEqual(box.value as? String, "Not ticked")
        let message = app.staticTexts["entry.terms.missing"]
        XCTAssertFalse(message.exists)
        let before = email.frame
        attach("entry-unticked")

        for id in ["entry.apple", "entry.google", "entry.email"] {
            let button = app.buttons[id]
            if id == "entry.google" && !button.exists { continue }
            button.tap()
            XCTAssertTrue(message.waitForExistence(timeout: 3), "\(id) did not ask for the tick")
            XCTAssertFalse(app.textFields["entry.email.field"].exists, "\(id) started without the tick")
            XCTAssertFalse(app.activityIndicators["entry.busy"].exists, "\(id) started without the tick")
            XCTAssertTrue(button.isHittable, "\(id) opened something without the tick")
            XCTAssertEqual(email.frame, before, "the message moved the buttons")
        }
        attach("entry-asks-for-tick")

        app.buttons["entry.terms.privacy"].tap()
        let close = app.buttons.matching(NSPredicate(format: "label IN {'Done', 'Close'}")).firstMatch
        XCTAssertTrue(close.waitForExistence(timeout: 10), "the privacy notice did not open in the app")
        attach("entry-privacy")
        close.tap()

        XCTAssertTrue(box.waitForExistence(timeout: 5))
        box.tap()
        XCTAssertTrue(box.isSelected)
        XCTAssertEqual(box.value as? String, "Ticked")
        XCTAssertFalse(message.exists)
        XCTAssertEqual(email.frame, before, "ticking moved the buttons")
        attach("entry-ticked")
        email.tap()
        let field = app.textFields["entry.email.field"]
        XCTAssertTrue(field.waitForExistence(timeout: 5))
        field.tap()
        field.typeText("alex@example.invalid")
        app.buttons["entry.send_code"].tap()
        XCTAssertTrue(app.textFields["entry.code.field"].waitForExistence(timeout: 10))
    }

    @MainActor private func attach(_ name: String) {
        let attachment = XCTAttachment(screenshot: XCUIScreen.main.screenshot())
        attachment.name = name
        attachment.lifetime = .keepAlways
        add(attachment)
    }
}
