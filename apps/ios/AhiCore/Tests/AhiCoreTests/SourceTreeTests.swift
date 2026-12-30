import XCTest
@testable import AhiCore

/// Twin of Android `SourceTreeTest`: every row of apps/shared/connection_tree.json.
final class SourceTreeTests: XCTestCase {
    private var table: URL {
        URL(fileURLWithPath: #filePath).deletingLastPathComponent().deletingLastPathComponent().deletingLastPathComponent()
            .deletingLastPathComponent().deletingLastPathComponent().appendingPathComponent("shared/connection_tree.json")
    }

    func testEveryRowOfTheSharedTable() throws {
        let json = try XCTUnwrap(JSONSerialization.jsonObject(with: Data(contentsOf: table)) as? [String: Any])
        let rows = try XCTUnwrap(json["rows"] as? [[String: Any]])
        XCTAssertGreaterThanOrEqual(rows.count, 24)
        var words = Set<SourceWord>()
        for row in rows {
            let name = row["name"] as! String
            let sources = (row["sources"] as! [[String: Any]]).map { s in
                TreeSource(source: RunSource(rawValue: s["source"] as! String)!, pathCase: PathCase(rawValue: s["case"] as! String)!,
                           first: LinkLook(rawValue: s["first"] as! String)!, second: LinkLook(rawValue: s["second"] as! String)!,
                           minutes: s["minutes"] as? Int)
            }
            let tree = SourceTree.of(sources, focused: (row["focused"] as? String).flatMap(RunSource.init(rawValue:)))
            XCTAssertEqual(tree.visible.map(\.rawValue), row["visible"] as? [String], name)
            XCTAssertEqual(tree.more, row["more"] as? Int, name)
            XCTAssertEqual(tree.hiddenPending, row["hidden_pending"] as? Bool, name)
            XCTAssertEqual(tree.trunk.rawValue, row["trunk"] as? String, name)
            XCTAssertEqual(Dictionary(uniqueKeysWithValues: tree.words.map { ($0.key.rawValue, $0.value.rawValue) }),
                           row["words"] as? [String: String], name)
            words.formUnion(tree.words.values)
        }
        XCTAssertEqual(words, Set(SourceWord.allCases))
    }
}
