# delivery_serial_numbers – dokumentácia pre programátora

Modul pre Odoo 19 (`depends: sale_stock`). Vlastná evidencia sériových čísel pri výdaji, nezávislá od natívneho `stock.lot` a `tracking`. Návod pre používateľa je v [MANUAL.md](MANUAL.md).

## Štruktúra modulu

```
delivery_serial_numbers/
├── __manifest__.py              # metadáta, závislosť sale_stock, poradie dátových súborov
├── __init__.py
├── README.md                # tento súbor (pre programátora)
├── MANUAL.md                # návod pre používateľa
├── models/
│   ├── __init__.py
│   ├── serial_mask.py           # parsovanie a overenie tvaru SN (bez závislosti na Odoo)
│   ├── product_template.py      # product.template: serial_on_delivery, serial_format, serial_kit
│   │                            # + model product.serial.kit.component (komponenty sady)
│   ├── delivery_serial.py       # NOVÝ model delivery.serial + pomocné metódy
│   ├── stock_move.py            # stock.move: väzba na SN, dialóg, kontroly
│   ├── stock_picking.py         # stock.picking: kontrola pri potvrdení, dáta pre report
│   └── account_move.py          # account.move: SN pre faktúru / dobropis
├── security/
│   ├── security.xml             # privilege + skupina „úprava SN po potvrdení“ (chránený režim)
│   └── ir.model.access.csv      # prístupové práva k delivery.serial
├── views/
│   ├── product_views.xml        # sekcia „Sériové čísla“ na karte Sklad produktu
│   ├── delivery_serial_views.xml# zoznam, vyhľadávanie, akcia, menu „Sériové čísla“
│   ├── stock_move_views.xml     # formulár dialógu „Zadať SN“
│   └── stock_picking_views.xml  # stĺpec + tlačidlo v riadkoch, karta „Sériové čísla“
├── static/src/
│   └── serial_kit_enter.js      # Enter v „Číslo produktu“ → skok na „Sériové číslo“ (skenovanie sád)
└── report/
    └── report_templates.xml     # blok SN v PDF dodacieho listu a faktúry
```

### models/product_template.py
- `serial_on_delivery` (Boolean, label „Sériové čísla“): zapína zadávanie SN pri výdaji. Product variant ho dedí cez `_inherits`.
- `serial_format` (Char): maska tvaru SN, prázdna = bez kontroly.
- `serial_kit` (Boolean, „Sada SN“): jeden kus obsahuje viac komponentov s vlastnými SN. `serial_format` sa vtedy ignoruje.
- `serial_kit_component_ids` (One2many `product.serial.kit.component`): voliteľný zoznam čísiel produktov v sade.
- Model `product.serial.kit.component` má polia `product_tmpl_id`, `sequence`, `code` (unikátny v rámci produktu, `strip()`) a `name`.
- `_check_serial_format` (constrains): maska musí obsahovať aspoň jeden zástupný znak.

### models/serial_mask.py
Čisté Python funkcie bez Odoo, dajú sa testovať samostatne.
- `parse_mask(mask)` → zoznam tokenov `(druh, znak)`, druh je `any` (x), `digit` (9), `alpha` (A) alebo `lit` (pevný znak, `\` = escape).
- `apply_mask(value, mask)` → hodnota v správnom tvare alebo `None`. Najprv skúsi presnú zhodu, potom odstráni pevné znaky zo vstupu a doplní ich na správne miesta.

### models/delivery_serial.py: model `delivery.serial`
Jeden záznam predstavuje jedno SN na jednom pohybe.

| Pole | Typ | Popis |
|---|---|---|
| `name` | Char | sériové číslo (orezávajú sa medzery na začiatku a konci) |
| `move_id` | Many2one `stock.move` | povinné, `ondelete=cascade` |
| `picking_id` | related, store | dodací list |
| `product_id` | related, store | produkt |
| `partner_id` | related, store | zákazník (partner dodacieho listu) |
| `sale_order_id` | related, store | objednávka cez `move_id.sale_line_id` |
| `date` | related, store | `picking_id.date_done` |
| `state` | related, store | stav pohybu |
| `direction` | compute, store | `out` = dodané, `in` = vrátené (zdroj je zákazník) |
| `company_id` | related, store | firma |

Polia pre sady:

| Pole | Typ | Popis |
|---|---|---|
| `is_kit` | Boolean | nastaví sa v `create` podľa `product.serial_kit` (uložené, nemení sa pri zmene produktu) |
| `kit_index` | Integer, readonly | číslo sady (kusu) na pohybe, priraďuje sa vždy automaticky v `create` |
| `component_code` | Char | číslo produktu komponentu |
| `group_label` | compute, store | druhá úroveň zoskupenia pod produktom: sada → „<dodací list> – sada n“, inak „<dodací list>“ |
| `display_serial` | compute, store | „kód : SN“ pre sady, inak SN; používa sa v reportoch, logu a vyhľadávaní |

Konštanta `KIT_SEPARATOR = ":"`.

Metódy:
- `_check_done_protection()`: ak záznam patrí k hotovému pohybu a používateľ nemá skupinu chráneného režimu, vyhodí `UserError`. Volá sa v `create`, `write` a `unlink`.
- `_split_kit_input(name, code, product)`: pre sady rozdelí „kód : SN“ a overí kód voči `serial_kit_component_ids`. Vracia `(code, name)` alebo vyhodí `ValidationError`.
- `_assign_kit_index(move, code, pending)`: vráti prvú sadu (od 1), v ktorej daný kód ešte nie je. Zopakovaný kód teda začne novú sadu a číslo sady sa nezadáva.
- `action_open_sale_order()`: akcia po kliknutí na riadok v prehľade (`<list action="action_open_sale_order" type="object">`). Otvorí `sale_order_id`, ak naň má používateľ prístup (`has_access('read')`), inak `picking_id`.
- `_serial_key()`: `(component_code or '', name)` je identita SN pre duplicity a vratky.
- `_normalize_serial(name, product)`: `strip()` + `apply_mask` podľa `product.serial_format`, pri nezhode vyhodí `ValidationError`.
- `create` / `write`: volajú `_normalize_serial`. `write` s `name` sa robí po záznamoch, lebo každý môže mať iný produkt.
- `_group_for_report(serials)`: vracia `[(názov produktu, [riadok, ...]), ...]` pre QWeb. Pri sadách je riadok „kód : SN, kód : SN“, pri viacerých sadách s prefixom „Sada n:“.
- `_net_delivered_count(product, name, exclude_moves, component_code)`: počet hotových dodaní mínus vratiek daného SN. Vracia `(net, posledné_dodanie)` a používa sa pri kontrole duplicít.

### models/stock_move.py: `stock.move`
- `delivery_serial_ids`: One2many na `delivery.serial`.
- `needs_delivery_serial` (compute): produkt má `serial_on_delivery` a pohyb ide k zákazníkovi alebo od neho.
- `serial_format` (related): tvar SN, zobrazuje sa v dialógu.
- `serial_kit` (related), `serial_kit_hint` (compute, zoznam kódov komponentov do dialógu).
- `delivery_serial_can_edit` (compute, `depends_context uid`): `True` pre nepotvrdené pohyby, pre `done` iba so skupinou `PROTECTED_GROUP`, pre `cancel` nikdy. Riadi `readonly` v dialógu.
- `write()`: ak sa menia `delivery_serial_ids` na hotovom pohybe, overí skupinu, po zápise spustí `_check_delivery_serials()` (pri chybe rollback cez `UserError`) a zavolá `_log_delivery_serial_change()`.
- `_log_delivery_serial_change(before)`: `message_post` do chatteru dodacieho listu s odobratými a pridanými SN.
- Konštanta `PROTECTED_GROUP = "delivery_serial_numbers.group_delivery_serial_edit_done"`.
- `delivery_serial_info` (compute): text „zadané / potrebné“, napr. `2 / 3`.
- `_delivery_serial_expected_qty()`: `quantity` prepočítané na základnú MJ produktu.
- `action_open_delivery_serials()`: otvorí dialóg (`view_stock_move_delivery_serial_form`).
- `action_copy_serials_from_origin()`: pri vratke skopíruje SN z `origin_returned_move_id`.
- `_check_delivery_serials()`: vracia zoznam chybových textov. Kontroluje celé číslo a počet SN (pri sadách volá `_check_kit_serials`), potom `_check_serial_duplicates`.
- `_check_kit_serials(expected)`: počet sád = `expected`. So zoznamom komponentov musí mať každá sada každý kód, bez neho musia mať všetky sady rovnakú množinu kódov.
- `_check_serial_duplicates()`: duplicity `_serial_key` v pohybe, už dodané a nevrátené SN, vratka nedodaného SN.

### models/stock_picking.py: `stock.picking`
- `delivery_serial_ids`: One2many cez `picking_id` (len na čítanie, pre kartu „Sériové čísla“).
- `has_delivery_serial_moves` (compute): či zobraziť stĺpec a kartu.
- `_action_done()`: pred `super()` zavolá `_check_delivery_serials()` a pri chybe vyhodí `UserError`. Ak sú niektoré pohyby `picked`, kontroluje len tie.
- `_get_delivery_serials_for_report()`: dáta pre PDF.

### models/account_move.py: `account.move`
- `_get_delivery_serials_for_report()`: ide cestou `invoice_line_ids.sale_line_ids.move_ids` a berie len hotové pohyby.
  - `out_invoice`: dodané SN mínus vrátené,
  - `out_refund`: vrátené SN,
  - iné typy: prázdny zoznam.

### views/
| Súbor | Dedí z | Čo pridáva |
|---|---|---|
| `product_views.xml` | `stock.view_template_property_form` | sekcia `delivery_serial` (checkbox, Sada SN, tvar, nápoveda) a `delivery_serial_kit` (komponenty sady) na začiatku karty `inventory` |
| `delivery_serial_views.xml` | – | list (klik na riadok → `action_open_sale_order`), search (filtre Potvrdené/Dodané/Vrátené/Sady, zoskupenie Produkt/Zákazník/Dodávka-sada), akcia `action_delivery_serial` (predvolene `search_default_group_product` + `search_default_group_doc`), menu „Sériové čísla“ pod `stock.menu_stock_inventory_control` |
| `stock_move_views.xml` | – | samostatný formulár `stock.move` (priority 1000) pre dialóg: editovateľný list SN (pri sade aj stĺpce `kit_index` a `component_code`), `readonly=not delivery_serial_can_edit`, varovanie chráneného režimu, tvar SN |
| `stock_picking_views.xml` | `stock.view_picking_form` | v liste `move_ids`: stĺpec `delivery_serial_info` a tlačidlo `action_open_delivery_serials` (pred „Details“); karta `delivery_serials` za kartou Operácie |

### static/src/serial_kit_enter.js
- `patch(ListRenderer.prototype)` → `applyCellKeydownEditModeStayOnRow`. Enter v bunke `td[name=component_code]` vnútri `.o_field_widget[name=delivery_serial_ids]` presunie fokus na ďalšiu bunku v riadku (`findNextFocusableOnRow`), čiže funguje ako Tab.
- Enter v poslednej bunke ostáva štandardný (`editNextRecord`), teda nový riadok s fokusom na prvej editovateľnej bunke (`component_code`, lebo `kit_index` je readonly).
- Ostatné zoznamy v Odoo neovplyvňuje.
- Načítava sa cez `assets` → `web.assets_backend` v `__manifest__.py`.

### report/report_templates.xml
- `delivery_serials_block`: znovupoužiteľná tabuľka, očakáva premennú `serial_groups`.
- `report_delivery_document_serials`: dedí `stock.report_delivery_document`, blok je za `stock_move_line_table`.
- `report_invoice_document_serials`: dedí `account.report_invoice_document`, blok je za `invoice_line_table`.

### security/security.xml
- `res_groups_privilege_delivery_serial`: privilege „Sériové čísla – úprava po potvrdení“ v kategórii `base.module_category_supply_chain`, zobrazuje sa vo formulári používateľa ako výber Nie/Povolené.
- `group_delivery_serial_edit_done`: skupina „Povolené“, implikuje `stock.group_stock_user`.

### security/ir.model.access.csv
- `delivery.serial` a `product.serial.kit.component`:
  - `base.group_user`: iba čítanie.
  - `stock.group_stock_user`: čítanie, zápis, vytváranie, mazanie.

### Tok dát
```
product.template.serial_on_delivery
        │
sale.order.line ──> stock.move (needs_delivery_serial) ──< delivery.serial
        │                 │                                  (name, direction)
        │                 └─ stock.picking._action_done() → _check_delivery_serials()
        │
account.move.line.sale_line_ids → account.move._get_delivery_serials_for_report()
```

### Kde čo upraviť
- **Pravidlá kontroly:** `stock_move.py` → `_check_delivery_serials()`
- **Pravidlá tvaru (nové zástupné znaky):** `serial_mask.py` → `_PLACEHOLDERS`, `_char_ok()`
- **Sady (formát vstupu, priraďovanie, kontrola):** `delivery_serial.py` → `KIT_SEPARATOR`, `_split_kit_input()`, `_assign_kit_index()`; `stock_move.py` → `_check_kit_serials()`
- **Kedy sa vyžaduje SN:** `stock_move.py` → `_compute_needs_delivery_serial()`
- **Chránený režim (kto smie meniť po potvrdení):** `security/security.xml`, `stock_move.py` → `PROTECTED_GROUP`, `_compute_delivery_serial_can_edit()`
- **Správanie Enter pri skenovaní:** `static/src/serial_kit_enter.js`
- **Vzhľad v PDF:** `report/report_templates.xml` → `delivery_serials_block`
- **Výber SN na faktúre:** `account_move.py`
- **Čo sa otvorí po kliknutí na SN:** `delivery_serial.py` → `action_open_sale_order()`
- **Stĺpce v prehľade SN:** `views/delivery_serial_views.xml`

## Technické poznámky

- Model `delivery.serial`. SN sa viaže na pohyb `stock.move` a z neho sa odvodzujú produkt, zákazník, dodací list, objednávka, dátum a smer (`out` = dodané, `in` = vrátené).
- SN sa zadáva pri pohyboch k zákazníkovi alebo od zákazníka (`location usage = customer`). Pri viackrokovom výdaji je to teda až posledný krok.
- Kontrola prebieha v `stock.picking._action_done()`.
- Do vlastných QWeb šablón:
  ```xml
  <t t-call="delivery_serial_numbers.delivery_serials_block">
      <t t-set="serial_groups" t-value="o._get_delivery_serials_for_report()"/>
  </t>
  ```
  Funguje na `stock.picking` aj `account.move`. Ak potrebuješ vlastné formátovanie, metóda vracia `[(názov produktu, [SN, ...]), ...]`.
