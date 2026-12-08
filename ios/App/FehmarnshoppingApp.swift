import SwiftUI

/// Hela appen är en sida (samma som i Android-appen) mellan ett blågrönt fält under statusraden och sidans bakgrund.
@main
struct FehmarnshoppingApp: App {
    private let prices: Prices = {
        let p = Prices()
        p.refreshInBackground()
        return p
    }()

    var body: some Scene {
        WindowGroup {
            ZStack {
                Color("PageBackground").ignoresSafeArea()
                VStack(spacing: 0) {
                    Color("Brand").frame(height: 0).background(Color("Brand").ignoresSafeArea(edges: .top))
                    WebView(prices: prices)
                }
            }
        }
    }
}
