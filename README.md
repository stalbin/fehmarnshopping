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
data/                     alla insamlade priser
.github/workflows/nightly.yml  nattlig uppdatering och publicering på GitHub Pages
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

Öppna sedan `site/index.html` i en webbläsare. Om du vill hämta BorderShop och Nielsen's själv kör du `python3 -I scripts/scrape.py bordershop data` och `python3 -I scripts/scrape.py nielsen data`. Varje hämtning tar en stund, eftersom skriptet frågar långsamt.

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
- Årgångar får skilja högst tre år. För colheita och vintage måste året vara exakt.

Om monopolet har en annan flaskstorlek räknas priset om till samma mängd. Är storlekarna mer än 2,5 gånger olika, som en miniatyr mot en flaska eller en bag-in-box mot en flaska, jämförs priserna inte alls.

Automatisk parning kan bli fel. Hovra över ett pris på sidan för att se butikens eget produktnamn.

## Växelkurser

Standardkurserna är 1 EUR = 7,46 DKK, 11 SEK och 11,7 NOK. De kan ändras på sidan, och varje besökares val sparas i hens egen webbläsare.
