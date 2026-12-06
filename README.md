# Fehmarnshopping

En sökbar katalog över all dryck i tre butiker på Fehmarn. Den jämför priserna och gör en inköpslista per butik.

- **BorderShop**, Puttgarden (priser i DKK)
- **Nielsen's**, Burg (priser i EUR)
- **Calle**, Burg (priser i DKK)

Som jämförelse visas också monopolets pris hemma. Systembolaget visas på svenska, danska och tyska, och Vinmonopolet på norska. Sidan finns på svenska, danska, norska och tyska, och valutan kan bytas mellan SEK, NOK, DKK och EUR.

Godis och tobak är inte med.

## Hur det hänger ihop

```
scripts/scrape.py         hämtar BorderShop och Nielsen's (körs varje natt)
scripts/build.py          parar ihop samma vara i butikerna och lägger till monopolpriser → cat.json
scripts/make_app.py       fyller i mallen med data och datum → site/index.html
scripts/app_template.html själva sidan (HTML, CSS, JS och alla språk)
scripts/manual/           hjälpskript för priser som hämtas för hand
scripts/make_icons.py     ritar appikonen (webb och Android)
web/                      PWA-filer som kopieras till site/: manifest, service worker, ikoner, integritetspolicy
android/                  Android-appen (Trusted Web Activity) för Google Play
assetlinks/               innehållet till repot stalbin.github.io (verifierar appen mot webbplatsen)
data/                     alla insamlade priser
.github/workflows/nightly.yml  nattlig uppdatering och publicering på GitHub Pages
.github/workflows/android.yml  bygger och signerar Android-appen (AAB) när du startar det
```

`site/` och `cat.json` byggs om varje gång och ligger inte i git.

## Lägga upp på GitHub (görs en gång)

1. Skapa ett nytt, tomt repo på github.com, till exempel `fehmarnshopping`. Lägg inte till någon README eller licens där.
2. Skicka upp koden från den här mappen:

   ```bash
   git remote add origin https://github.com/DITT-NAMN/fehmarnshopping.git
   ```

   ```bash
   git push -u origin main
   ```

3. På GitHub, gå till **Settings → Pages** och välj **GitHub Actions** under *Source*.
4. Gå till **Settings → Actions → General** och välj **Read and write permissions** under *Workflow permissions*.
5. Gå till fliken **Actions**, välj *Nightly price update* och klicka på **Run workflow** för att köra första gången.

Sidan hamnar på `https://DITT-NAMN.github.io/fehmarnshopping/`. Därefter uppdateras den varje natt klockan 02:00 svensk tid. De nya priserna sparas också i `data/` i repot.

Om en butik inte svarar en natt behålls gårdagens priser. Ett nytt resultat som är mycket mindre än det gamla sparas inte heller, så en trasig hämtning tömmer aldrig sidan.

## Bygga sidan lokalt

Allt som behövs är Python 3. Inga paket behöver installeras.

```bash
python3 -I scripts/build.py data cat.json
```

```bash
python3 -I scripts/make_app.py cat.json scripts/app_template.html site/index.html data/calle_date.txt data/systembolaget_date.txt data/vinmonopolet_date.txt
```

Öppna sedan `site/index.html` i en webbläsare. Service workern och installationen fungerar bara via http, till exempel med `python3 -m http.server -d site`.

`make_app.py` skriver ett komplett HTML-dokument och kopierar filerna i `web/`. Med `FRAGMENT=1` skrivs i stället bara själva sidan, utan `<head>`, vilket behövs för kopian på claude.ai. Om du vill hämta BorderShop och Nielsen's själv kör du `python3 -I scripts/scrape.py bordershop data` och `python3 -I scripts/scrape.py nielsen data`. Varje hämtning tar en stund, eftersom skriptet frågar långsamt.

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

Standardkurserna är 1 EUR = 7,46 DKK, 11 SEK och 11,7 NOK. De kan ändras på sidan, och varje besökares val sparas i hens egen webbläsare.

## iPhone och iPad

På iPhone installeras sidan som webbapp från Safari: tryck på **Dela** och välj **Lägg till på hemskärmen**. Den öppnas då i helskärm med egen ikon och namnet *Fehmarn*, och visar senast hämtade priser utan nät. Sidan visar en gång en ruta som förklarar detta, bara på iPhone och iPad och inte i den installerade appen. Rutan försvinner när man stänger den.

På iPhone och iPad får alla fält 16 px text, annars zoomar Safari in när man trycker i sökrutan.

En app i App Store kräver en Mac med Xcode och ett betalt Apple-utvecklarkonto, och Apple brukar neka appar som bara visar en webbsida. Därför finns ingen sådan.

## Android-appen (Google Play)

Appen är en *Trusted Web Activity*. Den öppnar `https://stalbin.github.io/fehmarnshopping/` i helskärm i Chrome. Priserna uppdateras därför varje natt utan att appen behöver uppdateras. Paketnamnet är `io.github.stalbin.fehmarnshopping`.

Sidan fungerar också som installerbar webbapp (PWA) och visar de senast hämtade priserna när mobilen saknar nät.

### 1. Verifiera webbplatsen (en gång)
För att adressfältet ska försvinna i appen måste Chrome kunna läsa `https://stalbin.github.io/.well-known/assetlinks.json`.

1. Skapa ett publikt repo på GitHub som heter exakt **`stalbin.github.io`**.
2. Kör signeringen i steg 2. Den skriver `assetlinks/.well-known/assetlinks.json` med din nyckels fingeravtryck.
3. Lägg upp hela innehållet i mappen `assetlinks/` i det repot, alltså `.nojekyll`, `index.html` och `.well-known/assetlinks.json`. Filen `.nojekyll` behövs, annars publicerar GitHub inte mappar som börjar med punkt.
4. Kontrollera att https://stalbin.github.io/.well-known/assetlinks.json visas i webbläsaren.

### 2. Bygga och signera AAB-filen
Du behöver Java 17 och Android SDK (finns på datorn där appen byggdes).

```bash
android/sign.sh
```

Första gången skapar skriptet din **uppladdningsnyckel**, `~/fehmarnshopping-upload-key.jks`, och frågar efter ett lösenord som du hittar på. **Spara både nyckelfilen och lösenordet säkert**, till exempel i en lösenordshanterare och en säkerhetskopia. Utan dem kan du inte ladda upp nya versioner. Nyckeln ska aldrig in i git.

Skriptet bygger och signerar `android/fehmarnshopping-<versionCode>.aab` och skriver `assetlinks.json`.

### 3. Play Console
1. Skapa appen och välj **Play App Signing** (förvalt). Ladda upp AAB-filen till **Testning → Sluten testning**.
2. Google signerar om appen med en egen nyckel. Gå till **Test och release → Appintegritet** och kopiera *App signing key certificate → SHA-256*. Lägg till det som ett andra värde i listan `sha256_cert_fingerprints` i `assetlinks.json` i repot `stalbin.github.io`. Utan det värdet visar appen från Play ett adressfält.
3. Integritetspolicy: `https://stalbin.github.io/fehmarnshopping/privacy.html`
4. Innehållsklassificering: svara ja på frågan om alkohol (appen visar alkoholpriser men säljer inget).
5. Nya privata utvecklarkonton måste köra ett slutet test med **minst 12 testare i 14 dagar** innan appen får publiceras för alla.

### Bygga AAB-filen på GitHub
Arbetsflödet *Android app (AAB)* (`.github/workflows/android.yml`) bygger och signerar AAB-filen på GitHub, så du behöver inte göra det på datorn. Det körs bara när du startar det.

Första gången lägger du in två hemligheter under **Settings → Secrets and variables → Actions → New repository secret**:

| Namn | Värde |
|---|---|
| `UPLOAD_KEYSTORE_BASE64` | nyckelfilen som text. Kör `base64 -w0 ~/fehmarnshopping-upload-key.jks` och klistra in hela raden. |
| `UPLOAD_KEY_PASSWORD` | lösenordet till nyckeln |

Gå sedan till **Actions → Android app (AAB) → Run workflow**, fyll i `version_code` (1 högre än senaste uppladdningen i Play Console) och `version_name`, och starta. När körningen är klar finns filen under *Artifacts* längst ned på körningens sida, som en zip med AAB-filen i. Den sparas i 30 dagar.

### Ny version
Kör arbetsflödet ovan med ett högre `version_code`, eller höj `versionCode` (och gärna `versionName`) i `android/app/build.gradle` och kör `android/sign.sh` igen. Ladda sedan upp den nya filen. Det behövs bara om själva appskalet ändras, till exempel ikonen eller namnet. Priser och utseende kommer från webbsidan.
