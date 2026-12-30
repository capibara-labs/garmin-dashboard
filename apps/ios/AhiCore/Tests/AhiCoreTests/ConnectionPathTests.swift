import XCTest
@testable import AhiCore

/// Twin of Android `ConnectionPathTest`: every row of apps/shared/connection_cases.json, the Android ones too.
final class ConnectionPathTests: XCTestCase {
    private var table: URL {
        URL(fileURLWithPath: #filePath).deletingLastPathComponent().deletingLastPathComponent().deletingLastPathComponent()
            .deletingLastPathComponent().deletingLastPathComponent().appendingPathComponent("shared/connection_cases.json")
    }

    private func facts(_ j: [String: Any]) -> PathFacts {
        func text(_ k: String) -> String? { j[k] as? String }
        func flag(_ k: String) -> Bool? { j[k] as? Bool }
        var f = PathFacts(source: text("source").flatMap(RunSource.init(rawValue:)))
        f.platform = PathPlatform(rawValue: text("platform")!)!
        f.health = PathHealth(rawValue: text("health")!)!
        f.installed = flag("installed")
        f.claimed = flag("claimed")!
        f.permission = PathPermission(rawValue: text("permission")!)!
        f.background = flag("background")
        f.connected = flag("connected")!
        f.read = flag("read")!
        if let own = j["own"] as? [String: Any] {
            f.own = OwnRun(afterConnect: own["after_connect"] as! Bool, noDistance: own["no_distance"] as! Bool, minutes: own["minutes"] as! Int)
        }
        f.others = flag("others")!
        f.distanceOnly = flag("distance_only")!
        f.server = text("server").flatMap(PathServer.init(rawValue:))
        if let there = j["arrived"] as? [String: Any] { f.arrived = Arrived(counts: there["counts"] as! Bool, older: there["older"] as? Bool ?? false, minutes: there["minutes"] as? Int) }
        f.ran = flag("ran")!
        return f
    }

    func testEveryRowOfTheSharedTable() throws {
        let json = try XCTUnwrap(JSONSerialization.jsonObject(with: Data(contentsOf: table)) as? [String: Any])
        let defaults = try XCTUnwrap(json["defaults"] as? [String: Any])
        let rows = try XCTUnwrap(json["rows"] as? [[String: Any]])
        XCTAssertEqual(json["late_minutes"] as? Int, ConnectionPath.lateMinutes)
        XCTAssertGreaterThanOrEqual(rows.count, 50)
        var seen = Set<PathCase>()
        for row in rows {
            let name = row["name"] as! String
            let merged = defaults.merging(row["facts"] as! [String: Any]) { _, new in new }
            let path = ConnectionPath.of(facts(merged))
            seen.insert(path.pathCase)
            XCTAssertEqual(path.pathCase.rawValue, row["case"] as? String, name)
            XCTAssertEqual(path.first.rawValue, row["first"] as? String, name)
            XCTAssertEqual(path.second.rawValue, row["second"] as? String, name)
            XCTAssertEqual(path.action.rawValue, row["action"] as? String, name)
        }
        XCTAssertEqual(seen, Set(PathCase.allCases))
    }

    func testTheTableCoversEveryCase() throws {
        let json = try XCTUnwrap(JSONSerialization.jsonObject(with: Data(contentsOf: table)) as? [String: Any])
        let cases = try XCTUnwrap(json["rows"] as? [[String: Any]]).compactMap { $0["case"] as? String }
        XCTAssertEqual(Set(cases), Set(PathCase.allCases.map(\.rawValue)))
    }
}
