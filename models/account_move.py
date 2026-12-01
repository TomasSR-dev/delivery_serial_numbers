from odoo import models


class AccountMove(models.Model):
    _inherit = "account.move"

    def _get_delivery_serials_for_report(self):
        """SN k riadkom faktúry cez riadky objednávky → dodávky.
        Faktúra: dodané a nevrátené SN. Dobropis: vrátené SN."""
        self.ensure_one()
        Serial = self.env["delivery.serial"]
        if self.move_type not in ("out_invoice", "out_refund"):
            return []
        moves = self.invoice_line_ids.sale_line_ids.move_ids.filtered(lambda m: m.state == "done")
        serials = moves.delivery_serial_ids
        delivered = serials.filtered(lambda s: s.direction == "out")
        returned = serials.filtered(lambda s: s.direction == "in")
        if self.move_type == "out_refund":
            return Serial._group_for_report(returned)
        returned_keys = {(s.product_id.id,) + s._serial_key() for s in returned}
        return Serial._group_for_report(
            delivered.filtered(lambda s: (s.product_id.id,) + s._serial_key() not in returned_keys)
        )
