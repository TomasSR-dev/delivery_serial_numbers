from markupsafe import Markup

from odoo import _, api, fields, models
from odoo.exceptions import UserError

PROTECTED_GROUP = "delivery_serial_numbers.group_delivery_serial_edit_done"


class StockMove(models.Model):
    _inherit = "stock.move"

    delivery_serial_ids = fields.One2many(
        "delivery.serial", "move_id", string="Sériové čísla", copy=False
    )
    needs_delivery_serial = fields.Boolean(
        compute="_compute_needs_delivery_serial",
        help="Produkt má zapnuté SN pri výdaji a pohyb ide k zákazníkovi alebo od neho (vratka).",
    )
    serial_format = fields.Char(related="product_id.serial_format", string="Tvar SN")
    serial_kit = fields.Boolean(related="product_id.serial_kit", string="Sada SN")
    serial_kit_hint = fields.Char(string="Komponenty sady", compute="_compute_serial_kit_hint")
    delivery_serial_can_edit = fields.Boolean(compute="_compute_delivery_serial_can_edit")
    delivery_serial_info = fields.Char(
        string="SN", compute="_compute_delivery_serial_info"
    )

    @api.depends(
        "product_id.serial_on_delivery",
        "location_id.usage",
        "location_dest_id.usage",
    )
    def _compute_needs_delivery_serial(self):
        for move in self:
            move.needs_delivery_serial = bool(
                move.product_id.serial_on_delivery
                and "customer" in (move.location_id.usage, move.location_dest_id.usage)
            )

    @api.depends("product_id.serial_kit_component_ids.code")
    def _compute_serial_kit_hint(self):
        for move in self:
            move.serial_kit_hint = ", ".join(
                move.product_id.serial_kit_component_ids.mapped("code")
            ) or False

    @api.depends("needs_delivery_serial", "delivery_serial_ids", "quantity")
    def _compute_delivery_serial_info(self):
        for move in self:
            if not move.needs_delivery_serial:
                move.delivery_serial_info = False
            elif move.product_id.serial_kit:
                kits = len(set(move.delivery_serial_ids.mapped("kit_index")))
                move.delivery_serial_info = _(
                    "%(k)s / %(q)s sád (%(n)s SN)",
                    k=kits, q=move._delivery_serial_expected_qty(),
                    n=len(move.delivery_serial_ids),
                )
            else:
                move.delivery_serial_info = "%s / %s" % (
                    len(move.delivery_serial_ids),
                    move._delivery_serial_expected_qty(),
                )

    @api.depends("state")
    @api.depends_context("uid")
    def _compute_delivery_serial_can_edit(self):
        protected = self.env.user.has_group(PROTECTED_GROUP)
        for move in self:
            if move.state == "cancel":
                move.delivery_serial_can_edit = False
            elif move.state == "done":
                move.delivery_serial_can_edit = protected
            else:
                move.delivery_serial_can_edit = True

    def write(self, vals):
        if "delivery_serial_ids" not in vals:
            return super().write(vals)
        done_moves = self.filtered(lambda m: m.state == "done")
        if done_moves and not self.env.user.has_group(PROTECTED_GROUP):
            raise UserError(_(
                "Sériové čísla na potvrdenom dodacom liste môže meniť len používateľ "
                "s právom „Sériové čísla – úprava po potvrdení“."
            ))
        before = {m.id: m.delivery_serial_ids.mapped("display_serial") for m in done_moves}
        res = super().write(vals)
        if done_moves:
            errors = done_moves._check_delivery_serials()
            if errors:
                raise UserError(_("Sériové čísla nie sú v poriadku.\n\n- %s", "\n- ".join(errors)))
            done_moves._log_delivery_serial_change(before)
        return res

    def _log_delivery_serial_change(self, before):
        for move in self:
            old = before.get(move.id, [])
            new = move.delivery_serial_ids.mapped("display_serial")
            if sorted(old) == sorted(new):
                continue
            removed = sorted(set(old) - set(new))
            added = sorted(set(new) - set(old))
            body = Markup("<b>%s</b> – %s<br/>%s%s") % (
                _("SN upravené po potvrdení"),
                move.product_id.display_name,
                Markup("%s: %s<br/>") % (_("Odobraté"), ", ".join(removed)) if removed else "",
                Markup("%s: %s") % (_("Pridané"), ", ".join(added)) if added else "",
            )
            if move.picking_id:
                move.picking_id.message_post(body=body)

    def _delivery_serial_expected_qty(self):
        self.ensure_one()
        qty = self.product_uom._compute_quantity(self.quantity, self.product_id.uom_id)
        return int(qty) if float(qty).is_integer() else qty

    def action_open_delivery_serials(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": _("Sériové čísla – %s", self.product_id.display_name),
            "res_model": "stock.move",
            "res_id": self.id,
            "view_mode": "form",
            "views": [(self.env.ref("delivery_serial_numbers.view_stock_move_delivery_serial_form").id, "form")],
            "target": "new",
        }

    def action_copy_serials_from_origin(self):
        """Pri vratke prevezme SN z pôvodnej dodávky (nepotrebné potom zmaž)."""
        self.ensure_one()
        origin = self.origin_returned_move_id
        if not origin:
            raise UserError(_("Tento pohyb nie je vratka."))
        existing = {s._serial_key() for s in self.delivery_serial_ids}
        self.env["delivery.serial"].create([
            {
                "move_id": self.id,
                "name": s.name,
                "component_code": s.component_code,
                "kit_index": s.kit_index,
            }
            for s in origin.delivery_serial_ids
            if s._serial_key() not in existing
        ])
        return self.action_open_delivery_serials()

    def _check_delivery_serials(self):
        """Kontrola pred potvrdením (a pri úprave po potvrdení). Vráti zoznam chýb."""
        errors = []
        for move in self.filtered(lambda m: m.needs_delivery_serial and m.state != "cancel"):
            if move.product_uom.is_zero(move.quantity):
                continue
            product = move.product_id.display_name
            expected = move._delivery_serial_expected_qty()
            if not isinstance(expected, int):
                errors.append(_("%(p)s: množstvo %(q)s nie je celé číslo.", p=product, q=expected))
                continue
            if move.product_id.serial_kit:
                errors += move._check_kit_serials(expected)
            else:
                count = len(move.delivery_serial_ids)
                if count != expected:
                    errors.append(_(
                        "%(p)s: zadaných %(n)s SN, množstvo je %(q)s.",
                        p=product, n=count, q=expected,
                    ))
            errors += move._check_serial_duplicates()
        return errors

    def _check_kit_serials(self, expected):
        """Sada SN: počet sád = množstvo; ak má produkt zoznam komponentov,
        každá sada musí obsahovať každý komponent práve raz."""
        self.ensure_one()
        errors = []
        product = self.product_id.display_name
        serials = self.delivery_serial_ids
        indexes = sorted(set(serials.mapped("kit_index")))
        if len(indexes) != expected:
            errors.append(_(
                "%(p)s: zadaných %(k)s sád, množstvo je %(q)s.",
                p=product, k=len(indexes), q=expected,
            ))
        components = self.product_id.serial_kit_component_ids.mapped("code")
        code_sets = {}
        for index in indexes:
            codes = serials.filtered(lambda s: s.kit_index == index).mapped("component_code")
            code_sets[index] = set(codes)
            if components:
                missing = [c for c in components if c not in codes]
                if missing:
                    errors.append(_(
                        "%(p)s, sada %(n)s: chýba SN pre %(c)s.",
                        p=product, n=index, c=", ".join(missing),
                    ))
        # bez zoznamu komponentov: všetky sady musia mať rovnaké čísla produktov
        if not components and len({frozenset(c) for c in code_sets.values()}) > 1:
            errors.append(_(
                "%(p)s: sady nemajú rovnaké čísla produktov (%(d)s).",
                p=product,
                d="; ".join(
                    _("sada %(n)s: %(c)s", n=i, c=", ".join(sorted(c)))
                    for i, c in code_sets.items()
                ),
            ))
        return errors

    def _check_serial_duplicates(self):
        """Duplicity v rámci pohybu a voči iným hotovým dodávkam / vratkám."""
        self.ensure_one()
        errors = []
        Serial = self.env["delivery.serial"]
        product = self.product_id.display_name
        keys = [s._serial_key() for s in self.delivery_serial_ids]
        dupes = sorted({k for k in keys if keys.count(k) > 1})
        if dupes:
            errors.append(_(
                "%(p)s: duplicitné SN %(d)s.",
                p=product, d=", ".join(("%s : %s" % k) if k[0] else k[1] for k in dupes),
            ))
        is_return = self.location_id.usage == "customer"
        for code, name in set(keys):
            label = "%s : %s" % (code, name) if code else name
            net, last = Serial._net_delivered_count(
                self.product_id, name, exclude_moves=self, component_code=code or False
            )
            if not is_return and net > 0:
                errors.append(_(
                    "%(p)s: SN %(s)s už bolo dodané (%(who)s, %(doc)s) a nebolo vrátené.",
                    p=product, s=label,
                    who=last.partner_id.display_name or "-",
                    doc=last.picking_id.name or "-",
                ))
            if is_return and net <= 0:
                errors.append(_(
                    "%(p)s: SN %(s)s nie je evidované ako dodané zákazníkovi, nedá sa vrátiť.",
                    p=product, s=label,
                ))
        return errors
