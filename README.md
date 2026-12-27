# Fehmarnshopping

En Androidapp med en sökbar katalog över all dryck i fyra butiker på Fehmarn. Den jämför priserna och gör en inköpslista per butik.

- **BorderShop**, Puttgarden (priser i DKK)
- **Nielsen's**, Burg (priser i EUR)
- **Calle**, Burg (priser i DKK)
- **ALDI Nord**, Burg, Ehlers Kamp 8 (priser i EUR, inklusive tysk pant)

Som jämförelse visas också monopolets pris hemma. Systembolaget visas på svenska, danska och tyska, och Vinmonopolet på norska. Appen finns på svenska, danska, norska och tyska, och valutan kan bytas mellan SEK, NOK, DKK och EUR.

Godis och tobak är inte med.

Knappen (i) uppe till höger, bredvid ⋮, öppnar bruksanvisningen "Så fungerar appen" på alla fyra språken. Den visas också automatiskt när man har tryckt på knappen i välkomstrutan. Den finns i Android-appen, i iPhone-appen och på sidan, och texterna ligger i `guide` i `scripts/app_template.html`.

Det finns ingen webbplats. Sidan och en kopia av priserna ligger inne i appen, och appen hämtar nya priser från det här repot en gång om dagen (`data/prices-v2.json`). Appen är gratis i 3 dygn och låses sedan upp med ett engångsköp på 1 € i Google Play.

## Hur det hänger ihop

```
scripts/scrape.py         hämtar BorderShop, Nielsen's och ALDI (körs varje natt)
scripts/rates.py          hämtar ECB:s referenskurser för SEK och NOK till data/rates.json (körs varje natt)
scripts/build.py          parar ihop samma vara i butikerna och lägger till monopolpriser → cat.json
scripts/make_app.py       skriver prisfilen data/prices.json och appens sida index.html
scripts/app_template.html själva sidan (HTML, CSS, JS och alla språk)
scripts/manual/           hjälpskript för priser som hämtas för hand
scripts/make_icons.py     ritar appikonen (webb och Android)
icons/                    appikonen i stora storlekar (till Play)
android/                  Android-appen för Google Play
PRIVACY.md                integritetspolicy (länkas från Play)
data/                     alla insamlade priser
data/prices-v2.json       prisfilen som appen laddar ner, byggs varje natt (med ALDI)
data/prices.json          samma utan ALDI, för appversioner från före ALDI
.github/workflows/nightly.yml  nattlig uppdatering av priserna
.github/workflows/android.yml  bygger och signerar Android-appen (AAB) när du startar det
```

`site/` och `cat.json` byggs om varje gång och ligger inte i git. `data/prices-v2.json` och `data/prices.json` ligger i git, eftersom apparna hämtar dem därifrån.

**Två prisfiler.** Appversioner från före ALDI har ingen ALDI-kolumn på sidan och klarar inte ALDI-varor i prisfilen. De hämtar fortfarande `data/prices.json`, som byggs med `NO_ALDI=1` och alltså saknar ALDI. Nya appversioner hämtar `data/prices-v2.json`, som har ALDI. Nattjobbet bygger båda.

**Varor som är slut tas bort.** Nielsen's och ALDI anger om en vara är slut (Nielsen's `"available"` per variant, ALDI schema.org `availability` på produktsidan). Sådana varor tas inte med i prisfilerna, eftersom de inte går att köpa och annars kan visas som billigast. Calles lagerstatus följer med när priserna hämtas för hand. BorderShop visar ingen lagerstatus i sina listor.

## Lägga upp på GitHub (görs en gång)

1. Skapa ett nytt, tomt repo på github.com, till exempel `fehmarnshopping`. Lägg inte till någon README eller licens där.
2. Skicka upp koden från den här mappen:

   ```bash
   git remote add origin https://github.com/DITT-NAMN/fehmarnshopping.git
   ```

   ```bash
   git push -u origin main
   ```

3. Gå till **Settings → Actions → General** och välj **Read and write permissions** under *Workflow permissions*.
4. Gå till fliken **Actions**, välj *Nightly price update* och klicka på **Run workflow** för att köra första gången.

Därefter uppdateras priserna varje natt klockan 02:00 svensk tid och sparas i `data/` i repot. Appen hämtar `https://raw.githubusercontent.com/stalbin/fehmarnshopping/main/data/prices-v2.json` (äldre appversioner `…/data/prices.json`). Repot måste därför vara publikt och heta så, annars får appen inga nya priser. Adressen står i `android/app/src/main/java/io/github/stalbin/fehmarnshopping/Prices.java`.

**Växelkurser.** Nattjobbet hämtar också Europeiska centralbankens referenskurser för SEK och NOK (`scripts/rates.py` → `data/rates.json`), och `make_app.py` lägger dem i prisfilen som `t.fx`. Appen räknar med dem om användaren inte har skrivit in en egen kurs (sparas som `fp-SEKm`/`fp-NOKm`); knappen "Använd ECB:s kurser" i ⋮-menyn tar bort den egna kursen. Går ECB inte att nå behålls gårdagens kurser. Äldre appversioner bryr sig inte om `t.fx`.

Om en butik inte svarar en natt behålls gårdagens priser. Ett nytt resultat som är mycket mindre än det gamla sparas inte heller, så en trasig hämtning tömmer aldrig appen. Appen sparar heller aldrig en trasig eller avbruten fil.

## Bygga prisfilen lokalt

Allt som behövs är Python 3. Inga paket behöver installeras.

```bash
NO_ALDI=1 python3 -I scripts/build.py data cat.json
python3 -I scripts/make_app.py cat.json scripts/app_template.html site/index.html data/calle_date.txt data/systembolaget_date.txt data/vinmonopolet_date.txt data/prices.json
python3 -I scripts/build.py data cat-v2.json
python3 -I scripts/make_app.py cat-v2.json scripts/app_template.html site/index.html data/calle_date.txt data/systembolaget_date.txt data/vinmonopolet_date.txt data/prices-v2.json
```

`make_app.py` skriver prisfilen och sidan. Sidan läser priserna från `data.js`, som appen bygger av prisfilen. För att prova sidan i en webbläsare: lägg en `data.js` bredvid `site/index.html` med innehållet `window.FP=` följt av prisfilen och `;`, och kör `python3 -m http.server -d site`. Med `FRAGMENT=1` skrivs i stället bara själva sidan, utan `<head>`, vilket behövs för kopian på claude.ai. Om du vill hämta BorderShop, Nielsen's och ALDI själv kör du `python3 -I scripts/scrape.py bordershop data`, `python3 -I scripts/scrape.py nielsen data` och `python3 -I scripts/scrape.py aldi data`. Varje hämtning tar en stund, eftersom skriptet frågar långsamt.

## Priser som hämtas för hand

Tre källor går inte att hämta automatiskt. De uppdateras för hand då och då. Datumet för senaste hämtning visas överst på sidan, och det kommer från en datumfil per källa. Skriv dagens datum i filen när du har hämtat nya priser.

| Källa | Fil | Datumfil | Varför för hand |
|---|---|---|---|
| Calle | `data/calle.tsv`, `data/calle_urls.json` | `data/calle_date.txt` | calle.dk stoppar automatiska anrop |
| Systembolaget | `data/systembolaget.tsv` | `data/systembolaget_date.txt` | API:t delar inte längre produktdata |
| Vinmonopolet | `data/vinmonopolet.tsv` | `data/vinmonopolet_date.txt` | det öppna API:t saknar priser |

### Calle

`data/calle.tsv` har kolumnerna `kategori:underkategori`, `namn` och `pris i DKK`. `data/calle_urls.json` kopplar varje namn till Calles produkt-id, och produktlänken blir `https://www.calle.dk/da-dk/p-<id>`. Priserna läses från calle.dk:s sortimentssidor i en vanlig webbläsare.

### Systembolaget

`data/systembolaget.tsv` har kolumnerna `artikelnummer`, `kategori` (s = sprit, v = vin, o = öl, c = cider, a = alkoholfritt), `namn`, `ml`, `alkoholhalt` och `pris i SEK`. Priserna hämtades från listorna för fast sortiment på systembolaget.se, till exempel `/sortiment/sprit/fast-sortiment/?p=1`, sida för sida. Bara märken som också säljs på Fehmarn sparades. Använd inte Systembolagets interna API-nyckel.

### Vinmonopolet

`data/vinmonopolet.tsv` har kolumnerna `varenummer`, `kategori`, `namn`, `ml`, `alkoholhalt`, `pris i NOK` och `länk`. Så här uppdaterar du:

1. Öppna https://www.vinmonopolet.no i Chrome, Edge eller Firefox och öppna konsolen (F12 → Console).
2. Skriv `window.VMB = ` och klistra in innehållet i `data/vm_brands.json`. Avsluta med `;` och tryck Enter.
3. Klistra in innehållet i `scripts/manual/vinmonopolet.js` och tryck Enter.
4. Vänta ungefär en timme. Konsolen visar hur långt det har kommit. När den skriver `done` ligger resultatet i urklipp. Klistra in det i `data/vinmonopolet.tsv` så att filen ersätts.
5. Skriv dagens datum i `data/vinmonopolet_date.txt`, till exempel `2027-03-15`.

Skriptet sparar sina framsteg i webbläsaren. Om sidan laddas om kan du klistra in steg 2 och 3 igen, och då fortsätter det där det slutade.

### ALDI Nord

ALDI Nord har i regel samma priser i alla butiker, så webbsidans priser bör gälla butiken i Burg. Skriptet läser produktlistan i `https://www.aldi-nord.de/sitemaps/.aldi-nord-sitemap-products.xml` och sedan varje produktsida. Produktsidan har kategori, märke, namn, pris, förpackning, pant och literpris. `data/aldi_cats.json` minns kategorin för varje sida, så en natt hämtar bara dryckernas sidor (några hundra) och sidor som är nya i listan. Första körningen går igenom alla cirka 2 400 sidor och tar ungefär en timme. Hyllpriset är utan pant, men panten (0,25 € för burkar och engångsflaskor) läggs till i appen, eftersom den bara kan lämnas tillbaka i Tyskland. Resultatet sparas i `data/aldi.json`.

## Hur varor paras ihop

`build.py` parar ihop samma vara i butikerna efter namn, storlek och alkoholhalt. Mot monopolen är reglerna strängare:

- Orden som skiljer namnen åt får bara vara beskrivande (till exempel *Original*, *London Dry*, *Single Malt*).
- Vinets färg måste stämma, liksom om vinet är mousserande eller stilla.
- Spritsorten måste stämma (rom är inte vodka).
- Fristående nummer måste stämma (No.1 är inte No.3).
- Åldern skrivs på många sätt (*12y*, *12 YO*, *12-årig*, *12 år*, *12 Years*) och räknas som samma ord. 12 år möter aldrig 18 år. Står åldern bara på ena sidan får den vara högst fem år (*Bushmills Original 5 YO* = *Bushmills Original*), så *Bushmills 10* aldrig jämförs med *Bushmills Original* och vanlig *Loch Lomond* aldrig med *Loch Lomond 21 YO*.
- Årgångar får skilja högst tre år. För colheita och vintage måste året vara exakt.

Om monopolet har en annan flaskstorlek räknas priset om till samma mängd. Säljs varan på Fehmarn i flak eller back, till exempel 24 × 33 cl, jämförs en burk med monopolets styckpris, som sedan gångras med antalet. Är storlekarna mer än 2,5 gånger olika, som en miniatyr mot en flaska eller en bag-in-box mot en flaska, jämförs priserna inte alls.

I katalogen kan man filtrera på storlek per flaska eller burk: upp till 35 cl, 36–50, 51–69, 70–99, 100–150 och från 151 cl. Antalet burkar i ett flak räknas ut från totalvolymen och burkstorleken i någon av butikernas namn, eller läses direkt ur namnet (`pack_count` i `build.py`).

Sökrutan letar i alla butikers namn, butiksnamnet och sorten på alla fyra språken. Orden måste stå fritt, så *gin* hittar gin men inte *ginger* eller *original*. Ger det ingen träff alls, till exempel medan man skriver *tubo*, räcker det att ordet börjar så. Storlekar som *70 cl*, *0,7* eller *1 l* jämförs med flaskans eller burkens storlek, så *gin 70 cl* hittar också gin som heter *0,7 l*.

Automatisk parning kan bli fel. Hovra över ett pris på sidan för att se butikens eget produktnamn.

## Växelkurser

Standardkurserna är 1 EUR = 7,46 DKK, 11 SEK och 11,7 NOK. De kan ändras i menyn, och varje användares val sparas i den egna telefonen.

## iPhone-appen (App Store)

Mappen `ios/` innehåller iPhone-versionen (SwiftUI och WKWebView, iOS 16 och senare). Den fungerar som Android-appen:
samma sida och samma prisfil packas in, och appen hämtar nya priser från repot när dess kopia är äldre än 6 timmar.
Bundle-id är `io.github.stalbin.fehmarnshopping`.

- `ios/prepare.py` bygger sidan med `scripts/make_app.py --page`, byter köptexterna från Google Play/Google-kontot
  till App Store/Apple-ID, kopierar `data/prices-v2.json` och ritar ikonen (1024×1024) med `scripts/make_icons.py`.
  Allt hamnar i `ios/Generated`, som inte ligger i git.
- `ios/App/WebView.swift` visar sidan på adressen `fpapp://app/` och bygger `data.js` av prisfilen; länkar till butikerna
  och monopolen öppnas i Safari. Sidan talar med appen via `window.FPApp` (state, buy, restore, copy), som i Android.
- `ios/App/Prices.swift` hämtar och sparar prisfilen (aldrig en trasig fil), `ios/App/Unlock.swift` sköter provperioden
  och köpet via StoreKit 2.
- **Provperiod och köp:** 3 dygn från första öppningen, sedan engångsköpet (`unlock` i Google Play, `fehmarn_unlock_app` i App Store). Första öppningen sparas också i
  iPhonens nyckelring, så provperioden börjar inte om när appen installeras om. "Återställ köp" finns på sidan.

**Bygga.** En iPhone-app kan bara byggas med Xcode på en Mac. Arbetsflödet *iPhone app* (`.github/workflows/ios.yml`)
gör det på en Mac hos GitHub (gratis, eftersom repot är publikt): det kör `prepare.py`, skapar Xcode-projektet med
XcodeGen, bygger, kör testerna och sparar skärmbilder på svenska, danska, norska och tyska (artefakten
**iphone-screenshots**). Det startas när `ios/` eller sidan ändras, eller för hand.
Med en Mac: `python3 -I ios/prepare.py && cd ios && xcodegen generate && open Fehmarnshopping.xcodeproj`.

**App Store** (kräver Apple Developer Program, 99 USD om året):
1. Skapa appen i App Store Connect med bundle-id `io.github.stalbin.fehmarnshopping`.
2. Under *Köp inom appen* skapar du två icke förbrukningsbara produkter: `fehmarn_unlock_app` (priset, t.ex. 12 kr) och
   `fehmarn_trial_2_days` med priset 0 och namnet "3-day Trial". Den senare är hur Apple vill att en tidsbegränsad provperiod
   före ett engångsköp ska se ut (App Review Guidelines 3.1.1); välkomstrutan på iPhone startar den.
3. Signering och uppladdning till TestFlight läggs till i arbetsflödet när kontot är aktiverat.

Apple granskar appar som mest visar en webbsida extra noga (riktlinje 4.2). Appen har egna funktioner (priser utan nät,
köp, kopiering till urklipp), men granskningen kan ändå be om mer. Apple kan också vilja att provperioden visas som en
egen produkt med priset 0 (riktlinje 3.1.1), som i de andra iPhone-apparna.

## Android-appen (Google Play)

Appen visar sidan i en WebView. Sidan (`index.html`, byggd av mallen) och en kopia av `data/prices-v2.json` packas in i appen när den byggs. Paketnamnet är `io.github.stalbin.fehmarnshopping`.

- **Priser:** När appen startar och dess priser är äldre än 6 timmar hämtar den en ny `prices-v2.json` från repot. Första skärmen väntar högst 6 sekunder på den. Utan nät visar appen de senast hämtade priserna, eller kopian i appen.
- **Länkar:** Länkar till butikerna och monopolen öppnas i telefonens webbläsare.
- **Uppdateringar:** Ändringar i sidans utseende eller funktioner kräver en ny version i Play, men priserna gör det inte.

Koden ligger i `android/app/src/main/java/io/github/stalbin/fehmarnshopping/`. `MainActivity.java` sköter fönstret och kopplingen till sidan, `Prices.java` prisfilen och `Unlock.java` provperioden och köpet.

### Provperiod och engångsköp
Appen är gratis i 3 dygn, räknat från första installationen. Därefter visar den en skärm där man låser upp appen med ett engångsköp. Första gången appen öppnas visar den en välkomstruta om provperioden och priset, med en OK-knapp (samma ruta som på iPhone, men där startar knappen provperioden). Efter välkomstrutan öppnas bruksanvisningen. Under provperioden står det i ⋮-menyn hur lång tid som är kvar, och man kan köpa direkt därifrån.

- **Produkt i Play Console:** produkten heter `unlock` (en *engångsprodukt*, inte en prenumeration). Priset sätts i Play Console, och Play räknar om det till köparens valuta. Appen visar det pris som Play anger.
- **Bekräftelse:** Köpet bekräftas av appen själv, så det behövs ingen egen server. Google återbetalar köp som inte bekräftats inom 3 dagar.
- **Återställ köp:** Knappen *Återställ köp* frågar Google Play igen. Det behövs till exempel på en ny telefon.
- **Utan nät:** Ett köp som en gång har lästs in sparas i appen. En köpt app är därför öppen även utan nät.
- **Begränsning:** Den som avinstallerar och installerar om appen får en ny provperiod.

Så lägger du in köpet i Play Console (efter att första AAB-filen är uppladdad):

1. **Betalningsprofil:** Skapa en betalningsprofil under **Konfigurera → Betalningsprofil**. Det krävs för att ta betalt.
2. **Produkt:** Gå till **Tjäna pengar med Play → Produkter → Appprodukter (engångsprodukter)** och skapa en produkt med id `unlock`, namn *Lås upp Fehmarnshopping* och pris 1 €. Aktivera den.
3. **Testare:** Lägg till dina testares Google-konton under **Inställningar → Licenstestning**. De kan då provköpa utan att betala.

Köpet fungerar bara när appen är installerad från Play, till exempel via sluten testning. I en egen testversion visar menyn provperioden, men köpknappen ger ett felmeddelande.

### 2. Bygga och signera AAB-filen
Du behöver Java 17 och Android SDK (finns på datorn där appen byggdes).

```bash
android/sign.sh
```

Första gången skapar skriptet din **uppladdningsnyckel**, `~/fehmarnshopping-upload-key.jks`, och frågar efter ett lösenord som du hittar på. **Spara både nyckelfilen och lösenordet säkert**, till exempel i en lösenordshanterare och en säkerhetskopia. Utan dem kan du inte ladda upp nya versioner. Nyckeln ska aldrig in i git.

Skriptet bygger och signerar `android/fehmarnshopping-<versionCode>.aab`. Ange versionen så här: `android/sign.sh 2 1.1` (versionCode 2, versionName 1.1). Utan värden blir det 1 och 1.0.

### 3. Play Console
1. Skapa appen och välj **Play App Signing** (förvalt). Ladda upp AAB-filen till **Testning → Sluten testning**.
2. Integritetspolicy: `https://github.com/stalbin/fehmarnshopping/blob/main/PRIVACY.md`
3. Under **Appinnehåll → Ekonomiska funktioner/Annonser** svarar du att appen inte har reklam. Under *Prissättning* väljer du **Gratis**. Engångsköpet ligger i appen.
4. Lägg in engångsköpet enligt *Provperiod och engångsköp* ovan.
5. Innehållsklassificering: svara ja på frågan om alkohol (appen visar alkoholpriser men säljer inget).
6. Nya privata utvecklarkonton måste köra ett slutet test med **minst 12 testare i 14 dagar** innan appen får publiceras för alla.

### Bygga AAB-filen på GitHub
Arbetsflödet *Android app (AAB)* (`.github/workflows/android.yml`) bygger och signerar AAB-filen på GitHub, så du behöver inte göra det på datorn. Det körs bara när du startar det.

Första gången lägger du in två hemligheter under **Settings → Secrets and variables → Actions → New repository secret**:

| Namn | Värde |
|---|---|
| `UPLOAD_KEYSTORE_BASE64` | nyckelfilen som text. Kör `base64 -w0 ~/fehmarnshopping-upload-key.jks` och klistra in hela raden. |
| `UPLOAD_KEY_PASSWORD` | lösenordet till nyckeln |

Gå sedan till **Actions → Android app (AAB) → Run workflow**, fyll i `version_code` (1 högre än senaste uppladdningen i Play Console) och `version_name`, och starta. När körningen är klar finns filen under *Artifacts* längst ned på körningens sida, som en zip med AAB-filen i. Den sparas i 30 dagar.

### Ny version
Kör arbetsflödet ovan med ett högre `version_code`, eller höj `versionCode` (och gärna `versionName`) i `android/app/build.gradle` och kör `android/sign.sh` igen. Ladda sedan upp den nya filen. Det behövs när sidan eller appen ändras, men inte för nya priser.
