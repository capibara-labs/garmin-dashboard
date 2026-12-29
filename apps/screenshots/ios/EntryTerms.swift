import XCTest

extension XCUIApplication {
    /// The terms checkbox of the entry screen: every sign-in starts by ticking it. Leaves a ticked box alone.
    @MainActor func acceptTerms() {
        let box = buttons["entry.terms"]
        XCTAssertTrue(box.waitForExistence(timeout: 8), "no terms checkbox on the entry screen")
        if !box.isSelected { box.tap() }
    }
}
