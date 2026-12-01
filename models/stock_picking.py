from odoo import _, api, fields, models
from odoo.exceptions import UserError


class StockPicking(models.Model):
    _inherit = "stock.picking"

    delivery_serial_ids = fields.One2many(
        "delivery.serial", "picking_id", string="Sériové čísla", readonly=True
    )
    has_delivery_serial_moves = fields.Boolean(compute="_compute_has_delivery_serial_moves")

    @api.depends("move_ids.needs_delivery_serial")
    def _compute_has_delivery_serial_moves(self):
        for picking in self:
            picking.has_delivery_serial_moves = any(picking.move_ids.mapped("needs_delivery_serial"))

    def _action_done(self):
        errors = []
        for picking in self:
            moves = picking.move_ids
            # ak sú niektoré pohyby označené ako „picked“, Odoo potvrdí len tie
            if any(moves.mapped("picked")):
                moves = moves.filtered("picked")
            picking_errors = moves._check_delivery_serials()
            if picking_errors:
                errors.append("%s:\n- %s" % (picking.name, "\n- ".join(picking_errors)))
        if errors:
            raise UserError(_("Sériové čísla nie sú v poriadku.\n\n%s", "\n\n".join(errors)))
        return super()._action_done()

    def _get_delivery_serials_for_report(self):
        self.ensure_one()
        return self.env["delivery.serial"]._group_for_report(self.move_ids.delivery_serial_ids)
