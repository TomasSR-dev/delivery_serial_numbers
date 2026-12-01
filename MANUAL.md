# Sériové čísla pri výdaji – používateľský manuál

Sériové čísla (SN) sa zadávajú až pri dodaní zákazníkovi. Príjem, výroba ani sklad ich nesledujú.

## Funkcie

- Na produkte je checkbox **Sériové čísla** a voliteľný **tvar SN** (napr. `xxxxx/xx`, `xxx.x`).
- **Sada SN:** produkt, ktorý obsahuje viac komponentov s vlastnými SN. Zadáva sa `číslo produktu : SN` a v prehľade sú sady rozbaliteľné pod hlavným produktom.
- Zadané SN sa kontroluje voči tvaru; chýbajúce `/` `.` `-` sa doplnia automaticky.
- Na dodacom liste sa SN zadávajú ručne alebo skenerom.
- Pri potvrdení dodacieho listu modul kontroluje:
  - počet SN = dodané množstvo,
  - žiadne duplicitné SN v rámci dodacieho listu,
  - SN ešte nebolo dodané (alebo bolo medzitým vrátené),
  - pri vratke musí byť SN predtým dodané zákazníkovi.
- Úprava SN aj po potvrdení dodacieho listu, ale len v chránenom režime (právo musí byť povolené) a so záznamom do histórie.
- Vratky: SN sa dajú prevziať z pôvodnej dodávky jedným tlačidlom.
- Tlač: tabuľka *Produkt | Sériové čísla* na dodacom liste, na faktúre (dodané a nevrátené SN) a na dobropise (vrátené SN).
- Vyhľadávanie: zoznam všetkých SN so zákazníkom, dodacím listom, objednávkou a dátumom.

## Závislosti

- `sale_stock` (Predaj + Sklad)

## Inštalácia

1. Skopíruj priečinok `delivery_serial_numbers` do adresára s addonmi (lokálne `./addons`).
2. Reštartuj Odoo: `docker compose restart odoo`
3. Zapni režim vývojára (`/odoo?debug=1`).
4. Aplikácie → **Aktualizovať zoznam aplikácií**.
5. Zruš filter „Aplikácie“, vyhľadaj „Sériové čísla pri výdaji“ a klikni na **Aktivovať**.

Po zmene kódu: Aplikácie → modul → **Aktualizovať**, alebo
`docker compose exec odoo odoo -u delivery_serial_numbers -d <databáza> --stop-after-init --db_host=db -r odoo -w odoo`

## Nastavenie

Na produkte → karta **Sklad** → sekcia **Sériové čísla**:

- zaškrtni **Sériové čísla**,
- voliteľne vyplň **Tvar sériového čísla** (pri sade sa nepoužíva),
- ak jeden kus obsahuje viac komponentov s vlastnými SN, zaškrtni **Sada SN** (pozri nižšie),
- štandardné **Sledovanie** (šarže / SN) nechaj vypnuté.

### Tvar sériového čísla

| Znak | Význam |
|---|---|
| `x` | písmeno alebo číslica |
| `9` | iba číslica |
| `A` | iba písmeno |
| `\` + znak | znak doslova (napr. `\x` = písmeno x) |
| ostatné (`/` `.` `-` medzera …) | pevný znak, musí sa zhodovať |

| Tvar | Platné | Neplatné |
|---|---|---|
| `xxxxx/xx` | `12345/67`, `AB123/4C` | `1234/567`, `12345/6` |
| `xxx.x` | `123.4` | `1234`→ doplní sa na `123.4`; `12.34` |
| `999.9` | `123.4` | `12A.4` |
| `AA-99999` | `SK-12345` | `S1-12345` |

- Ak pevné znaky chýbajú (skener pošle `1234567`), modul ich doplní: `12345/67`.
- Ak SN do tvaru nesedí, nedá sa uložiť a zobrazí sa chyba.
- Prázdny tvar = akékoľvek SN.
- Zmena tvaru neovplyvní už zadané SN.

### Sada SN
Pre produkty, ktoré sa evidujú ako jeden kus, ale obsahujú viac menších dielov s vlastnými SN (napr. produkt 1236865).

1. Na produkte zaškrtni **Sériové čísla** a **Sada SN**.
2. Voliteľne vyplň **Komponenty sady**, teda zoznam čísiel produktov v sade (napr. `1236865-01`, `1236865-02`, …).
   - **Ak je zoznam vyplnený:** zadať sa dajú len tieto čísla a každá sada musí obsahovať každý komponent.
   - **Ak je prázdny:** zadať sa dá akékoľvek číslo produktu, ale všetky sady na riadku musia mať rovnaké čísla produktov.
3. Číslo sady sa nezadáva. Komponent sa zaradí do prvej sady, v ktorej ešte chýba. Zadanie `01, 02, 03, 01, 02, 03` teda vytvorí sadu 1 a sadu 2.

Zadávanie na dodacom liste (okno **Zadať SN**):
- do stĺpca *Sériové číslo* napíš alebo naskenuj `číslo produktu : SN`, napr. `1236865-01 : ABC123`. Rozdelí sa samo na *Číslo produktu* a *SN*,
- alebo vyplň stĺpce *Číslo produktu* a *Sériové číslo* zvlášť. Pri skenovaní:
  1. naskenuj **kód produktu**, Enter presunie kurzor na *Sériové číslo*,
  2. naskenuj **SN**, Enter vytvorí nový riadok s kurzorom na *Čísle produktu*,
  3. pokračuj ďalším kódom.

  Skener musí za kódom posielať Enter, čo je bežné výrobné nastavenie.
- stĺpec SN na riadku dodacieho listu ukazuje napr. `1 / 1 sád (4 SN)`.

Pri potvrdení sa kontroluje:
- počet sád = množstvo,
- úplnosť každej sady (ak je zoznam komponentov vyplnený),
- duplicity: rovnaké SN pri rovnakom čísle produktu nesmie byť dodané dvakrát.

Na dodacom liste a faktúre sa SN sady vypíšu ako `1236865-01 : ABC123, 1236865-02 : DEF456`. Pri viacerých kusoch sa riadky začínajú „Sada 1:“, „Sada 2:“.

**Prehľad:** v zozname **Sklad → Produkty → Sériové čísla** je sada pod hlavným produktom ako skupina „dodací list – sada n“. Po rozbalení vidíš komponenty s ich SN. SN komponentu sa dá vyhľadať priamo, aj podľa čísla produktu.

## Použitie

### Dodanie
1. Otvor dodací list. Pri produktoch s SN je stĺpec **SN** (napr. `0 / 3`) a tlačidlo s ikonou čiarového kódu **Zadať SN**.
2. V okne zadávaj SN. Skener po naskenovaní odošle Enter, čím sa pridá ďalší riadok.
3. **Uložiť**, potom **Potvrdiť** dodací list. Ak SN nesedia, dodací list sa nepotvrdí a zobrazí sa chyba s dôvodom.
4. Prehľad všetkých SN dodacieho listu je na karte **Sériové čísla**.

Pri čiastočnom dodaní (backorder) sa SN zadávajú len pre kusy, ktoré práve odchádzajú.

### Vratka
1. Na dodacom liste klikni na **Vrátiť**.
2. Na vratke otvor **Zadať SN** → **Prevziať SN z pôvodnej dodávky** a zmaž SN, ktoré sa nevracajú.
3. Potvrď vratku. SN sa v prehľade zobrazí ako *Vrátené* a dá sa znova predať.

### Úprava SN po potvrdení (chránený režim)
Štandardne sa SN po potvrdení dodacieho listu nedajú meniť. Úpravu treba používateľovi povoliť:

1. Nastavenia → **Používatelia** → vyber používateľa.
2. Karta **Prístupové práva**, sekcia *Supply chain* → **Sériové čísla – úprava po potvrdení** = **Povolené**. Ak riadok nevidíš, zapni režim vývojára.
3. Ulož.

Používateľ s týmto právom:
- otvorí na potvrdenom dodacom liste **Zadať SN**, uvidí žlté upozornenie „Chránený režim“ a môže SN meniť, pridávať a mazať,
- pri uložení prebehnú rovnaké kontroly ako pri potvrdení (počet, tvar, duplicity),
- zmena sa zapíše do histórie (chatter) dodacieho listu: kto, kedy, odobraté a pridané SN.

Odporúčanie: právo daj len vedúcemu skladu alebo administrátorovi a po oprave ho prípadne zase vypni.

### Vyhľadanie SN
**Sklad → Produkty → Sériové čísla**. Zoznam je zoskupený podľa **produktu** a pod ním podľa **dodávky** (pri sadách podľa **dodávky – sady**). Skupiny sa rozbaľujú kliknutím.

- **Klik na riadok** otvorí objednávku, ku ktorej bolo SN zadané. Ak objednávka nie je (napr. dodanie bez objednávky) alebo na ňu nemáš prístup, otvorí sa dodací list.
- Vyhľadávať sa dá podľa SN, čísla produktu (komponentu sady), produktu, zákazníka, dodacieho listu alebo objednávky.
- Na plochý zoznam bez skupín zruš zoskupenie vo vyhľadávacom poli (krížik pri „Produkt > Dodávka / sada“).

## Obmedzenia

- Po potvrdení dodacieho listu sa SN dajú upraviť len s právom „Sériové čísla – úprava po potvrdení“.
- Ak bola faktúra už vytlačená alebo odoslaná, uložené PDF faktúry sa po úprave SN nezmení.
- Faktúra berie SN z celého riadku objednávky. Pri čiastočnej fakturácii jedného riadku sa teda na každej faktúre zobrazia všetky jeho SN.
- PDF faktúry sa ukladá pri prvej tlači alebo odoslaní, preto fakturuj až po dodaní, aby na nej SN boli.
- Množstvo produktu s SN musí byť celé číslo v základnej mernej jednotke produktu.
