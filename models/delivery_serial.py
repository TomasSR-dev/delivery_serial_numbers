from collections import OrderedDict

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError

from .serial_mask import apply_mask

KIT_SEPARATOR = ":"


class DeliverySerial(models.Model):
    _name = "delivery.serial"
    _description = "Sériové číslo pri výdaji"
    _order = "date desc, picking_id, kit_index, id"

    name = fields.Char("Sériové číslo", required=True, index=True)
    move_id = fields.Many2one(
        "stock.move", "Pohyb", required=True, ondelete="cascade", index=True
    )
    picking_id = fields.Many2one(
        related="move_id.picking_id", string="Dodací list", store=True, index=True
    )
    product_id = fields.Many2one(
        related="move_id.product_id", string="Produkt", store=True, index=True
    )
    partner_id = fields.Many2one(
        related="move_id.picking_id.partner_id", string="Zákazník", store=True, index=True
    )
    sale_order_id = fields.Many2one(
        related="move_id.sale_line_id.order_id", string="Objednávka", store=True
    )
    date = fields.Datetime(
        related="move_id.picking_id.date_done", string="Dátum", store=True
    )
    state = fields.Selection(related="move_id.state", string="Stav pohybu", store=True)
    direction = fields.Selection(
        [("out", "Dodané"), ("in", "Vrátené")],
        string="Smer",
        compute="_compute_direction",
        store=True,
    )
    company_id = fields.Many2one(related="move_id.company_id", store=True)

    # --- Sada SN: hlavný produkt obsahuje viac komponentov s vlastnými SN ---
    is_kit = fields.Boolean(
        "Je sada", readonly=True,
        help="Nastaví sa pri vytvorení podľa voľby produktu „Sada SN“.",
    )
    kit_index = fields.Integer(
        "Sada č.", readonly=True,
        help="Poradie kusu hlavného produktu na riadku dodacieho listu (1, 2, …). "
        "Priraďuje sa automaticky: komponent ide do prvej sady, v ktorej ešte chýba.",
    )
    component_code = fields.Char("Číslo produktu", index=True)
    group_label = fields.Char(
        "Dodávka / sada", compute="_compute_group_label", store=True,
        help="Druhá úroveň zoskupenia pod produktom: pri sade „dodací list – sada n“, "
        "inak dodací list.",
    )
    display_serial = fields.Char("SN (zobrazenie)", compute="_compute_display_serial", store=True)

    @api.depends("move_id.location_id.usage", "move_id.location_dest_id.usage")
    def _compute_direction(self):
        for rec in self:
            rec.direction = "in" if rec.move_id.location_id.usage == "customer" else "out"

    @api.depends("is_kit", "kit_index", "move_id.picking_id.name", "move_id.reference")
    def _compute_group_label(self):
        for rec in self:
            doc = rec.move_id.picking_id.name or rec.move_id.reference or "-"
            rec.group_label = (
                _("%(doc)s – sada %(n)s", doc=doc, n=rec.kit_index) if rec.is_kit else doc
            )

    @api.depends("is_kit", "component_code", "name")
    def _compute_display_serial(self):
        for rec in self:
            if rec.is_kit and rec.component_code:
                rec.display_serial = "%s %s %s" % (rec.component_code, KIT_SEPARATOR, rec.name)
            else:
                rec.display_serial = rec.name

    # ------------------------------------------------------------------
    # normalizácia vstupu
    # ------------------------------------------------------------------
    @api.model
    def _normalize_serial(self, name, product):
        """Oreže medzery a overí/doplní tvar podľa product.serial_format (nie pre sady)."""
        name = (name or "").strip()
        mask = product.serial_format
        if not name or not mask or product.serial_kit:
            return name
        formatted = apply_mask(name, mask)
        if formatted is None:
            raise ValidationError(_(
                "SN „%(sn)s“ nezodpovedá tvaru „%(mask)s“ (produkt %(p)s).\n"
                "x = písmeno/číslica, 9 = číslica, A = písmeno.",
                sn=name, mask=mask, p=product.display_name,
            ))
        return formatted

    @api.model
    def _split_kit_input(self, name, code, product):
        """Pre sadu vráti (číslo produktu, SN).

        Ak číslo produktu nie je vyplnené samostatne, očakáva vstup
        „číslo produktu : SN“ (napr. z ručného zadania alebo skenera).
        """
        name = (name or "").strip()
        code = (code or "").strip()
        if not code and KIT_SEPARATOR in name:
            code, name = (part.strip() for part in name.split(KIT_SEPARATOR, 1))
        if not code or not name:
            raise ValidationError(_(
                "Produkt %(p)s je sada SN – zadaj v tvare „číslo produktu %(sep)s SN“ "
                "(napr. 1236865-01 %(sep)s ABC123) alebo vyplň stĺpec Číslo produktu.",
                p=product.display_name, sep=KIT_SEPARATOR,
            ))
        allowed = product.serial_kit_component_ids.mapped("code")
        if allowed and code not in allowed:
            raise ValidationError(_(
                "Číslo produktu „%(c)s“ nepatrí do sady %(p)s. Povolené: %(a)s",
                c=code, p=product.display_name, a=", ".join(allowed),
            ))
        return code, name

    @api.model
    def _assign_kit_index(self, move, code, pending):
        """Zvolí číslo sady pre nový komponent – prvá sada, v ktorej tento
        komponent ešte nie je. Zadávanie 01, 02, 03, 01, 02, 03 teda vytvorí
        sadu 1 a sadu 2 bez toho, aby sa číslo sady muselo zadávať.

        pending = [(kit_index, code), ...] už priradené v tejto dávke.
        """
        used = {(s.kit_index, s.component_code) for s in move.delivery_serial_ids}
        used.update(pending)
        index = 1
        while (index, code) in used:
            index += 1
        return index

    @api.model_create_multi
    def create(self, vals_list):
        moves = self.env["stock.move"].browse(
            list({v["move_id"] for v in vals_list if v.get("move_id")})
        )
        move_by_id = {m.id: m for m in moves}
        pending_by_move = {}
        for vals in vals_list:
            move = move_by_id.get(vals.get("move_id"), self.env["stock.move"])
            product = move.product_id
            if product.serial_kit:
                code, name = self._split_kit_input(
                    vals.get("name"), vals.get("component_code"), product
                )
                pending = pending_by_move.setdefault(move.id, [])
                index = vals.get("kit_index") or self._assign_kit_index(move, code, pending)
                pending.append((index, code))
                vals.update(is_kit=True, component_code=code, name=name, kit_index=index)
            elif "name" in vals:
                vals["name"] = self._normalize_serial(vals["name"], product)
        records = super().create(vals_list)
        records._check_done_protection()
        return records

    def write(self, vals):
        self._check_done_protection()
        if "name" not in vals and "component_code" not in vals:
            return super().write(vals)
        for rec in self:
            rec_vals = dict(vals)
            if rec.is_kit:
                new_name = vals.get("name", rec.name)
                new_code = vals.get("component_code", rec.component_code)
                # nové „kód : SN“ v poli SN prepíše aj číslo produktu
                if "component_code" not in vals and KIT_SEPARATOR in (vals.get("name") or ""):
                    new_code = ""
                code, name = self._split_kit_input(new_name, new_code, rec.product_id)
                rec_vals.update(component_code=code, name=name)
            elif "name" in vals:
                rec_vals["name"] = self._normalize_serial(vals["name"], rec.product_id)
            super(DeliverySerial, rec).write(rec_vals)
        return True

    def unlink(self):
        self._check_done_protection()
        return super().unlink()

    def _check_done_protection(self):
        if self.filtered(lambda r: r.move_id.state == "done") and not self.env.user.has_group(
            "delivery_serial_numbers.group_delivery_serial_edit_done"
        ):
            raise UserError(_(
                "Sériové čísla na potvrdenom dodacom liste môže meniť len používateľ "
                "s právom „Sériové čísla – úprava po potvrdení“."
            ))

    # ------------------------------------------------------------------
    # otvorenie z prehľadu
    # ------------------------------------------------------------------
    def action_open_sale_order(self):
        """Klik na riadok v prehľade SN: otvorí objednávku, ku ktorej bolo SN zadané.
        Ak objednávka nie je (dodanie bez objednávky) alebo na ňu používateľ nemá
        prístup, otvorí dodací list."""
        self.ensure_one()
        order = self.sale_order_id
        if order and order.has_access("read"):
            return {
                "type": "ir.actions.act_window",
                "res_model": "sale.order",
                "res_id": order.id,
                "view_mode": "form",
                "views": [(False, "form")],
                "target": "current",
            }
        if self.picking_id:
            return {
                "type": "ir.actions.act_window",
                "res_model": "stock.picking",
                "res_id": self.picking_id.id,
                "view_mode": "form",
                "views": [(False, "form")],
                "target": "current",
            }
        raise UserError(_("SN %s nemá objednávku ani dodací list.", self.display_serial))

    # ------------------------------------------------------------------
    # pomocné metódy
    # ------------------------------------------------------------------
    def _serial_key(self):
        """Identita SN pre kontrolu duplicít: (číslo produktu alebo '', SN)."""
        self.ensure_one()
        return (self.component_code or "", self.name)

    @api.model
    def _group_for_report(self, serials):
        """[(názov produktu, [riadok, ...]), ...] v poradí produktov.

        Bežný produkt: riadok = SN.
        Sada: riadok = „Sada n: kód : SN, kód : SN“ (pri jednej sade bez „Sada 1:“).
        """
        groups = OrderedDict()
        for serial in serials.sorted(lambda s: (s.move_id.id, s.kit_index, s.id)):
            groups.setdefault(serial.product_id, self.browse())
            groups[serial.product_id] |= serial
        result = []
        for product, recs in groups.items():
            lines = recs.filtered(lambda r: not r.is_kit).mapped("name")
            kits = OrderedDict()
            for rec in recs.filtered("is_kit"):
                kits.setdefault((rec.move_id.id, rec.kit_index), []).append(rec.display_serial)
            single = len(kits) == 1
            for n, items in enumerate(kits.values(), start=1):
                text = ", ".join(items)
                lines.append(text if single else _("Sada %(n)s: %(t)s", n=n, t=text))
            result.append((product.display_name, lines))
        return result

    @api.model
    def _net_delivered_count(self, product, name, exclude_moves=None, component_code=False):
        """Koľkokrát je SN momentálne u zákazníka (dodané − vrátené), len hotové pohyby."""
        domain = [
            ("product_id", "=", product.id),
            ("name", "=", name),
            ("component_code", "=", component_code or False),
            ("state", "=", "done"),
        ]
        if exclude_moves:
            domain.append(("move_id", "not in", exclude_moves.ids))
        records = self.search(domain)
        out = len(records.filtered(lambda r: r.direction == "out"))
        back = len(records.filtered(lambda r: r.direction == "in"))
        return out - back, records.filtered(lambda r: r.direction == "out")[:1]
