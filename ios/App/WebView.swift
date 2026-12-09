import UIKit
import WebKit

/// Sidan (Web/index.html, samma som i Android-appen) i en WKWebView. Sidan ber om data.js, som appen bygger av den
/// nyaste prisfilen. Sidor och filer från appen själv har adressen fpapp://app/…; länkar till andra webbplatser
/// öppnas i Safari. Sidan talar med appen via window.FPApp (state, buy, restore, copy, och på iPhone trial), som i Android-appen.
enum WebView {
    @MainActor
    final class Coordinator: NSObject, WKURLSchemeHandler, WKScriptMessageHandler, WKNavigationDelegate, WKUIDelegate {
        static let scheme = "fpapp"
        private let prices: Prices
        private weak var web: WKWebView?
        private var unlock: Unlock?
        private var stopped = Set<ObjectIdentifier>()

        init(prices: Prices) { self.prices = prices }

        /// Skapar webbvyn och laddar sidan.
        func makeWebView() -> WKWebView {
            let config = WKWebViewConfiguration()
            config.setURLSchemeHandler(self, forURLScheme: Coordinator.scheme)
            config.userContentController.add(self, name: "fp")
            config.websiteDataStore = .default()                  // varukorg, filter och språk sparas i localStorage
            let web = WKWebView(frame: .zero, configuration: config)
            web.isOpaque = false
            web.backgroundColor = .clear
            web.scrollView.backgroundColor = .clear
            web.navigationDelegate = self
            web.uiDelegate = self
            attach(web)
            web.load(URLRequest(url: URL(string: "\(Coordinator.scheme)://app/index.html")!))
            return web
        }

        func attach(_ web: WKWebView) {
            self.web = web
            unlock = Unlock { [weak self] json in self?.send(json) }
            installBridge(state: unlock?.stateJson() ?? "{}")
            NotificationCenter.default.addObserver(forName: UIApplication.willEnterForegroundNotification, object: nil,
                                                   queue: .main) { [weak self] _ in
                Task { @MainActor in await self?.unlock?.refresh() }   // ett köp kan ha gjorts utanför appen
            }
        }

        /// window.FPApp i sidan (state, buy, trial, restore, copy). state() måste svara direkt, så det senaste läget ligger färdigt i sidan.
        private func installBridge(state: String) {
            guard let ucc = web?.configuration.userContentController else { return }
            ucc.removeAllUserScripts()
            let js = """
            window.__fpState=\(state);
            window.FPApp={
              state:function(){return JSON.stringify(window.__fpState||{})},
              buy:function(){webkit.messageHandlers.fp.postMessage({a:"buy"})},
              restore:function(){webkit.messageHandlers.fp.postMessage({a:"restore"})},
              trial:function(){webkit.messageHandlers.fp.postMessage({a:"trial"})},
              copy:function(t){webkit.messageHandlers.fp.postMessage({a:"copy",t:String(t)})}
            };
            """
            ucc.addUserScript(WKUserScript(source: js, injectionTime: .atDocumentStart, forMainFrameOnly: true))
        }

        private func send(_ json: String) {
            installBridge(state: json)
            web?.evaluateJavaScript("window.__fpState=\(json);window.fpState&&fpState(\(json))")
        }

        // MARK: Sidan anropar appen

        nonisolated func userContentController(_ ucc: WKUserContentController, didReceive message: WKScriptMessage) {
            let body = message.body as? [String: Any] ?? [:]
            let action = body["a"] as? String ?? ""
            let text = body["t"] as? String ?? ""
            Task { @MainActor in
                switch action {
                case "buy": await self.unlock?.buy()
                case "restore": await self.unlock?.restore()
                case "trial": await self.unlock?.startTrial()
                case "copy": UIPasteboard.general.string = text
                default: break
                }
            }
        }

        // MARK: Filer från appen (fpapp://app/…)

        nonisolated func webView(_ webView: WKWebView, start task: WKURLSchemeTask) {
            let path = task.request.url?.path ?? ""
            let id = ObjectIdentifier(task)
            Task.detached { [prices] in
                let found: (Data, String)?
                switch path {
                case "", "/", "/index.html":
                    found = Bundle.main.url(forResource: "index", withExtension: "html", subdirectory: "Web")
                        .flatMap { try? Data(contentsOf: $0) }.map { ($0, "text/html") }
                case "/data.js":
                    // kan vänta några sekunder på en pågående hämtning, därför utanför huvudtråden
                    found = (Data("window.FP=".utf8) + prices.current() + Data(";".utf8), "application/javascript")
                default:
                    found = nil
                }
                await MainActor.run {
                    guard !self.stopped.contains(id), let url = task.request.url else { self.stopped.remove(id); return }
                    if let (data, type) = found {
                        let resp = HTTPURLResponse(url: url, statusCode: 200, httpVersion: "HTTP/1.1",
                                                   headerFields: ["Content-Type": "\(type); charset=utf-8",
                                                                  "Cache-Control": "no-store"])!
                        task.didReceive(resp)
                        task.didReceive(data)
                        task.didFinish()
                    } else {
                        task.didFailWithError(URLError(.fileDoesNotExist))
                    }
                }
            }
        }

        nonisolated func webView(_ webView: WKWebView, stop task: WKURLSchemeTask) {
            let id = ObjectIdentifier(task)
            Task { @MainActor in self.stopped.insert(id) }
        }

        // MARK: Länkar till andra webbplatser öppnas i Safari

        func webView(_ webView: WKWebView, decidePolicyFor action: WKNavigationAction,
                     decisionHandler: @escaping @MainActor (WKNavigationActionPolicy) -> Void) {
            guard let url = action.request.url else { decisionHandler(.cancel); return }
            if url.scheme == Coordinator.scheme || url.scheme == "about" { decisionHandler(.allow); return }
            if action.targetFrame?.isMainFrame == false && action.navigationType == .other {
                decisionHandler(.allow)                             // inbäddat innehåll
                return
            }
            UIApplication.shared.open(url)
            decisionHandler(.cancel)
        }

        /// target="_blank"
        func webView(_ webView: WKWebView, createWebViewWith configuration: WKWebViewConfiguration,
                     for action: WKNavigationAction, windowFeatures: WKWindowFeatures) -> WKWebView? {
            if let url = action.request.url { UIApplication.shared.open(url) }
            return nil
        }

        /// Byggflödets skärmbilder: `-shot trial` öppnar menyn med provperioden och köpknappen, och `-shotJS "…"`
        /// kör ett skript i sidan (t.ex. fyller korgen eller väljer ett filter). Bara tillsammans med -screenshots.
        func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) {
            guard Unlock.screenshots else { return }
            var js = UserDefaults.standard.string(forKey: "shotJS") ?? ""
            if Unlock.shot == "trial" { js += ";document.getElementById('menuBtn').click()" }
            guard !js.isEmpty else { return }
            DispatchQueue.main.asyncAfter(deadline: .now() + 2) { webView.evaluateJavaScript(js) }
        }

        /// Om sidans process har avslutats (ont om minne) laddas sidan om.
        func webViewWebContentProcessDidTerminate(_ webView: WKWebView) { webView.reload() }
    }
}
