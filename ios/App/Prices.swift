import Foundation

/// Prisfilen {"t": {"date", ...}, "d": [...]}, som i Android-appen (Prices.java). Det nattliga GitHub-jobbet lägger
/// en ny i repot; appen hämtar den när den egna kopian är äldre än några timmar och sparar den i appens mapp.
/// Tills en hämtning har lyckats används kopian som byggts in i appen (Web/prices.json).
final class Prices: @unchecked Sendable {
    static let url = URL(string: "https://raw.githubusercontent.com/stalbin/fehmarnshopping/main/data/prices-v2.json")!   // med ALDI; prices.json (utan) är för appversioner från före ALDI
    private static let maxAge: TimeInterval = 6 * 3600     // det nattliga jobbet körs en gång per dygn
    private static let wait: TimeInterval = 6               // så länge första skärmen väntar på en hämtning

    private let file: URL
    private let done = DispatchSemaphore(value: 0)

    init() {
        let dir = FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0]
        try? FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
        file = dir.appendingPathComponent("prices-v2.json")
    }

    /// Hämtar en ny fil om vår är gammal. Gör ingenting (och väntar inte) när den är färsk.
    func refreshInBackground() {
        if let m = try? file.resourceValues(forKeys: [.contentModificationDateKey]).contentModificationDate,
           Date().timeIntervalSince(m) < Prices.maxAge {
            done.signal()
            return
        }
        var req = URLRequest(url: Prices.url, cachePolicy: .reloadIgnoringLocalCacheData, timeoutInterval: 20)
        req.setValue("application/json", forHTTPHeaderField: "Accept")
        URLSession.shared.dataTask(with: req) { [self] data, resp, _ in
            defer { done.signal() }
            guard (resp as? HTTPURLResponse)?.statusCode == 200, let data, Prices.usable(data) else { return }
            try? data.write(to: file, options: .atomic)          // aldrig en trasig eller avbruten fil
        }.resume()
    }

    /// De nyaste priserna vi har, som JSON-text. Kan vänta några sekunder på en pågående hämtning.
    func current() -> Data {
        _ = done.wait(timeout: .now() + Prices.wait)
        done.signal()                                              // fler anrop ska inte vänta igen
        let packed = Bundle.main.url(forResource: "prices", withExtension: "json", subdirectory: "Web")
            .flatMap { try? Data(contentsOf: $0) } ?? Data("{\"t\":{},\"d\":[]}".utf8)
        if let saved = try? Data(contentsOf: file), Prices.date(saved) >= Prices.date(packed) {
            return saved                                           // en nyare appversion kan ha nyare inbyggda priser
        }
        return packed
    }

    /// Godtar bara en hel fil med minst 100 varor och ett datum.
    static func usable(_ data: Data) -> Bool {
        guard let o = try? JSONSerialization.jsonObject(with: data) as? [String: Any],
              let d = o["d"] as? [Any], d.count >= 100,
              let t = o["t"] as? [String: Any], let date = t["date"] as? String, !date.isEmpty else { return false }
        return true
    }

    /// "2026-12-06" ur början av filen ({"t":{"date":"2026-12-06",...).
    static func date(_ data: Data) -> String {
        let head = String(decoding: data.prefix(300), as: UTF8.self)
        guard let r = head.range(of: "\"date\":\"") else { return "" }
        return String(head[r.upperBound...].prefix(10))
    }
}
