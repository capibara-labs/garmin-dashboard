import Foundation
import Security

/// A random value made once and kept in the Keychain (this device only): it ties a sign-in code to the phone that asked for it.
/// It survives signing out (port of Android `PhoneMark`).
enum PhoneMark {
    private static var query: [String: Any] {
        [kSecClass as String: kSecClassGenericPassword, kSecAttrService as String: "com.ahilallevas.app.mark", kSecAttrAccount as String: "mark"]
    }

    /// Read once per launch, so asking for a code and using it always send the same value, even if the Keychain cannot save it.
    static let value: String = read() ?? create()

    private static func read() -> String? {
        var q = query
        q[kSecReturnData as String] = true
        q[kSecMatchLimit as String] = kSecMatchLimitOne
        var out: CFTypeRef?
        guard SecItemCopyMatching(q as CFDictionary, &out) == errSecSuccess, let d = out as? Data else { return nil }
        return String(data: d, encoding: .utf8)
    }

    private static func create() -> String {
        let fresh = UUID().uuidString
        var q = query
        q[kSecValueData as String] = Data(fresh.utf8)
        q[kSecAttrAccessible as String] = kSecAttrAccessibleAfterFirstUnlockThisDeviceOnly
        SecItemAdd(q as CFDictionary, nil)
        return fresh
    }
}
