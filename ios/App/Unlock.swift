import Foundation
import Security
import StoreKit

/// Provperiod och engångsköp, som i Android-appen (Unlock.java): appen fungerar i 3 dygn från första öppningen (App Store kräver minst tre dagar),
/// sedan låses den upp med engångsköpet `fehmarn_unlock_app` i App Store (i Google Play heter det `unlock`) (icke förbrukningsbar produkt, ca 1 €).
/// Första öppningen sparas i nyckelringen (Keychain), som finns kvar om appen tas bort och installeras igen.
/// Gratisprodukten `fehmarn_trial_2_days` ("3-day Trial", icke förbrukningsbar; id:t har kvar "2_days" eftersom det inte går att ändra med priset 0) är hur Apple vill att en tidsbegränsad
/// provperiod före ett engångsköp ska se ut (App Review Guidelines 3.1.1). Välkomstrutan i sidan startar den; appen
/// fungerar även utan den. Om den hämtats räknas provperioden från det datumet, om det är tidigare.
/// Sidan visar läget; appen skickar det som JSON:
/// {trialEnd, owned, pending, price, trialItem, trialAvail, trialTaken, shotWelcome?, err?, none?}.
@MainActor
final class Unlock {
    static let product = "fehmarn_unlock_app"
    // Produkt-id:n är unika för hela utvecklarkontot i App Store (trial_2_days används av Arena-appen), därav prefixet.
    static let trialProduct = "fehmarn_trial_2_days"
    static let trialMs: Int64 = 3 * 24 * 3600 * 1000

    private let onChange: (String) -> Void
    private let defaults = UserDefaults.standard
    private(set) var trialEnd: Int64
    private var owned: Bool
    private var pending = false
    private var price: String
    private var storeProduct: Product?
    private var trialStoreProduct: Product?
    private var trialTaken = false
    private var updates: Task<Void, Never>?

    init(onChange: @escaping (String) -> Void) {
        self.onChange = onChange
        owned = defaults.bool(forKey: "owned")
        price = defaults.string(forKey: "price") ?? ""
        let start = Unlock.firstOpen()
        // Byggflödets skärmbilder (-screenshots): `-shot locked` visar låssidan, `-shot trial` provperioden med
        // köpknappen, `-shot welcome` välkomstrutan med knappen för gratis provperiod, och `-shotPrice "12 kr"` ger ett
        // exempelpris eftersom simulatorn inte har några produkter.
        switch Unlock.shot {
        case "locked": trialEnd = Unlock.nowMs() - 3600 * 1000
        case "trial", "welcome": trialEnd = Unlock.nowMs() + Unlock.trialMs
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
        let welcomeShot = Unlock.shot == "welcome"
        var o: [String: Any] = ["trialEnd": trialEnd, "owned": owned, "pending": pending, "price": price,
                                // i butiksbilderna (-screenshots utan -shot welcome) visas ingen välkomstruta
                                "trialItem": !Unlock.screenshots || welcomeShot,
                                "trialAvail": trialStoreProduct != nil || welcomeShot,
                                "trialTaken": trialTaken && !welcomeShot]
        if welcomeShot { o["shotWelcome"] = true }
        if err { o["err"] = true }
        if none { o["none"] = true }
        let data = (try? JSONSerialization.data(withJSONObject: o)) ?? Data("{}".utf8)
        return String(decoding: data, as: UTF8.self)
    }

    /// Läser köpet från App Store (återbetalt köp låser appen igen). Utan svar behålls senast kända läge.
    func refresh(reportNone: Bool = false) async {
        var has = false
        for await result in Transaction.currentEntitlements {
            guard case .verified(let t) = result, t.revocationDate == nil else { continue }
            if t.productID == Unlock.product { has = true }
            if t.productID == Unlock.trialProduct {
                trialTaken = true
                adoptStart(Int64(t.originalPurchaseDate.timeIntervalSince1970 * 1000))
            }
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

    /// Gratis provperiod: "köper" `fehmarn_trial_2_days` (priset 0). Avbrutet eller misslyckat köp gör inget; provperioden
    /// räknas ändå från första öppningen.
    func startTrial() async {
        if trialStoreProduct == nil { await loadProduct() }
        guard let p = trialStoreProduct else { onChange(stateJson(err: true)); return }
        if case .success(let result)? = try? await p.purchase(), case .verified(let t) = result { await t.finish() }
        await refresh()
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
        guard let products = try? await Product.products(for: [Unlock.product, Unlock.trialProduct]) else { return }
        trialStoreProduct = products.first { $0.id == Unlock.trialProduct }
        guard let p = products.first(where: { $0.id == Unlock.product }) else { onChange(stateJson()); return }
        storeProduct = p
        price = p.displayPrice                              // i köparens valuta, t.ex. "11,00 kr" eller "1,00 €"
        defaults.set(price, forKey: "price")
        onChange(stateJson())
    }

    static let screenshots = screenshotMode
    static var shot: String? { screenshots ? screenshotSetting("shot") : nil }
    static var shotPrice: String? { screenshots ? screenshotSetting("shotPrice") : nil }

    // MARK: - Första öppningen

    /// Provperioden räknas från ett tidigare datum (när gratisprodukten hämtades, t.ex. på en annan enhet).
    private func adoptStart(_ ms: Int64) {
        guard Unlock.shot == nil, ms > 0, ms + Unlock.trialMs < trialEnd else { return }
        trialEnd = ms + Unlock.trialMs
        UserDefaults.standard.set(NSNumber(value: ms), forKey: "first_open")
        Unlock.setKeychainInt("first_open", ms)
    }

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


// MARK: - Skärmbildsläget för App Store-bilderna
// Byggflödet tar butiksbilderna med testbygget (Debug) och startar appen med -screenshots.
// I App Store-versionen (Release) finns läget inte alls: det är alltid av och läser inga inställningar.
#if DEBUG
let screenshotMode = ProcessInfo.processInfo.arguments.contains("-screenshots")
func screenshotSetting(_ key: String) -> String? { screenshotMode ? UserDefaults.standard.string(forKey: key) : nil }
#else
let screenshotMode = false
func screenshotSetting(_ key: String) -> String? { nil }
#endif
