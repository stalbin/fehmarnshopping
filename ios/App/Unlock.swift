import Foundation
import Security
import StoreKit

/// Provperiod och engångsköp, som i Android-appen (Unlock.java): appen fungerar i 2 dygn från första öppningen,
/// sedan låses den upp med engångsköpet `unlock` i App Store (icke förbrukningsbar produkt, ca 1 €).
/// Första öppningen sparas i nyckelringen (Keychain), som finns kvar om appen tas bort och installeras igen.
/// Sidan visar läget; appen skickar det som JSON: {trialEnd, owned, pending, price, err?, none?}.
@MainActor
final class Unlock {
    static let product = "unlock"
    static let trialMs: Int64 = 2 * 24 * 3600 * 1000

    private let onChange: (String) -> Void
    private let defaults = UserDefaults.standard
    let trialEnd: Int64
    private var owned: Bool
    private var pending = false
    private var price: String
    private var storeProduct: Product?
    private var updates: Task<Void, Never>?

    init(onChange: @escaping (String) -> Void) {
        self.onChange = onChange
        owned = defaults.bool(forKey: "owned")
        price = defaults.string(forKey: "price") ?? ""
        let start = Unlock.firstOpen()
        // Byggflödets skärmbilder (-screenshots): `-shot locked` visar låssidan, `-shot trial` provperioden med
        // köpknappen, och `-shotPrice "12 kr"` ger ett exempelpris eftersom simulatorn inte har några produkter.
        switch Unlock.shot {
        case "locked": trialEnd = Unlock.nowMs() - 3600 * 1000
        case "trial": trialEnd = Unlock.nowMs() + Unlock.trialMs
        default: trialEnd = start + Unlock.trialMs
        }
        if price.isEmpty, let p = Unlock.shotPrice { price = p }
        updates = Task { [weak self] in
            for await result in Transaction.updates {
                if case .verified(let t) = result { await t.finish() }
                await self?.refresh()
            }
        }
        Task { await loadProduct(); await refresh() }
    }

    func stateJson(err: Bool = false, none: Bool = false) -> String {
        var o: [String: Any] = ["trialEnd": trialEnd, "owned": owned, "pending": pending, "price": price]
        if err { o["err"] = true }
        if none { o["none"] = true }
        let data = (try? JSONSerialization.data(withJSONObject: o)) ?? Data("{}".utf8)
        return String(decoding: data, as: UTF8.self)
    }

    /// Läser köpet från App Store (återbetalt köp låser appen igen). Utan svar behålls senast kända läge.
    func refresh(reportNone: Bool = false) async {
        var has = false
        for await result in Transaction.currentEntitlements {
            if case .verified(let t) = result, t.productID == Unlock.product, t.revocationDate == nil { has = true }
        }
        owned = has
        if has { pending = false }
        defaults.set(owned, forKey: "owned")
        onChange(stateJson(none: reportNone && !owned && !pending))
    }

    func buy() async {
        if storeProduct == nil { await loadProduct() }
        guard let p = storeProduct else { onChange(stateJson(err: true)); return }
        do {
            switch try await p.purchase() {
            case .success(let result):
                if case .verified(let t) = result { await t.finish() }
                await refresh()
            case .pending:
                pending = true
                onChange(stateJson())
            case .userCancelled:
                onChange(stateJson())
            @unknown default:
                onChange(stateJson())
            }
        } catch {
            onChange(stateJson(err: true))
        }
    }

    /// "Återställ köp": synkar med App Store (kan be om inloggning) och läser köpet igen.
    func restore() async {
        do {
            try await AppStore.sync()
            await refresh(reportNone: true)
        } catch {
            onChange(stateJson(err: true))
        }
    }

    private func loadProduct() async {
        guard let p = try? await Product.products(for: [Unlock.product]).first else { return }
        storeProduct = p
        price = p.displayPrice                              // i köparens valuta, t.ex. "11,00 kr" eller "1,00 €"
        defaults.set(price, forKey: "price")
        onChange(stateJson())
    }

    static let screenshots = ProcessInfo.processInfo.arguments.contains("-screenshots")
    static var shot: String? { screenshots ? UserDefaults.standard.string(forKey: "shot") : nil }
    static var shotPrice: String? { screenshots ? UserDefaults.standard.string(forKey: "shotPrice") : nil }

    // MARK: - Första öppningen

    private static func nowMs() -> Int64 { Int64(Date().timeIntervalSince1970 * 1000) }

    /// Tidigaste kända första öppning (nyckelringen eller UserDefaults), annars nu.
    private static func firstOpen() -> Int64 {
        let stored = [keychainInt("first_open"), (UserDefaults.standard.object(forKey: "first_open") as? NSNumber)?.int64Value]
            .compactMap { $0 }.filter { $0 > 0 }.min()
        let v = stored ?? nowMs()
        UserDefaults.standard.set(NSNumber(value: v), forKey: "first_open")
        if keychainInt("first_open") != v { setKeychainInt("first_open", v) }
        return v
    }

    private static func query(_ key: String) -> [String: Any] {
        [kSecClass as String: kSecClassGenericPassword,
         kSecAttrService as String: (Bundle.main.bundleIdentifier ?? "app") + ".unlock",
         kSecAttrAccount as String: key]
    }

    private static func keychainInt(_ key: String) -> Int64? {
        var q = query(key)
        q[kSecReturnData as String] = true
        q[kSecMatchLimit as String] = kSecMatchLimitOne
        var out: AnyObject?
        guard SecItemCopyMatching(q as CFDictionary, &out) == errSecSuccess, let d = out as? Data else { return nil }
        return Int64(String(decoding: d, as: UTF8.self))
    }

    private static func setKeychainInt(_ key: String, _ v: Int64) {
        let data = Data(String(v).utf8)
        let q = query(key)
        if SecItemUpdate(q as CFDictionary, [kSecValueData as String: data] as CFDictionary) == errSecItemNotFound {
            var add = q
            add[kSecValueData as String] = data
            add[kSecAttrAccessible as String] = kSecAttrAccessibleAfterFirstUnlock
            SecItemAdd(add as CFDictionary, nil)
        }
    }
}
