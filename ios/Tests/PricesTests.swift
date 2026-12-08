import XCTest
@testable import Fehmarnshopping

final class PricesTests: XCTestCase {
    func testDateFromStartOfFile() {
        XCTAssertEqual(Prices.date(Data(#"{"t":{"date":"2026-12-06","x":1},"d":[]}"#.utf8)), "2026-12-06")
        XCTAssertEqual(Prices.date(Data("{}".utf8)), "")
    }

    func testOnlyWholeFilesAreUsed() {
        let items = Array(repeating: "{}", count: 120).joined(separator: ",")
        XCTAssertTrue(Prices.usable(Data(#"{"t":{"date":"2026-12-06"},"d":[\#(items)]}"#.utf8)))
        XCTAssertFalse(Prices.usable(Data(#"{"t":{"date":"2026-12-06"},"d":[{}]}"#.utf8)))
        XCTAssertFalse(Prices.usable(Data(#"{"t":{"date":""},"d":[\#(items)]}"#.utf8)))
        XCTAssertFalse(Prices.usable(Data(#"{"t":{"date":"2026-12-06"},"d":["#.utf8)))
    }

    func testPackedPricesAreInTheApp() {
        let url = Bundle(for: Prices.self).url(forResource: "prices", withExtension: "json", subdirectory: "Web")
            ?? Bundle.main.url(forResource: "prices", withExtension: "json", subdirectory: "Web")
        XCTAssertNotNil(url)
        XCTAssertTrue(Prices.usable(try Data(contentsOf: XCTUnwrap(url))))
    }
}
