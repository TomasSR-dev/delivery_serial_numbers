from odoo import _, api, fields, models
from odoo.exceptions import ValidationError

from .serial_mask import parse_mask


class ProductTemplate(models.Model):
    _inherit = "product.template"

    serial_on_delivery = fields.Boolean(
        string="Sériové čísla",
        help="Pri dodaní zákazníkovi treba zadať sériové číslo pre každý kus. "
        "Na sklade sa SN nesledujú – štandardné Sledovanie nechaj vypnuté.",
    )
    serial_format = fields.Char(
        string="Tvar sériového čísla",
        help="Prázdne = ľubovoľné SN.\n"
        "x = písmeno alebo číslica, 9 = číslica, A = písmeno,\n"
        "ostatné znaky (/ . - medzera …) sa musia zhodovať presne,\n"
        "\\ pred znakom = znak berie doslova (napr. \\x).\n"
        "Príklady: xxxxx/xx, xxx.x, AA-99999",
    )

    serial_kit = fields.Boolean(
        string="Sada SN",
        help="Jeden kus produktu obsahuje viac komponentov s vlastnými SN. "
        "Pri dodaní sa zadáva „číslo produktu : SN“ pre každý komponent. "
        "Tvar SN sa pri sade nepoužíva.",
    )
    serial_kit_component_ids = fields.One2many(
        "product.serial.kit.component", "product_tmpl_id", string="Komponenty sady",
        help="Voliteľné. Ak je zoznam vyplnený, každá sada musí obsahovať SN pre každé "
        "číslo produktu práve raz a SN sa do sád priraďujú automaticky.",
    )

    @api.constrains("serial_format")
    def _check_serial_format(self):
        for product in self:
            if product.serial_format and not any(
                kind != "lit" for kind, _c in parse_mask(product.serial_format)
            ):
                raise ValidationError(_(
                    "Tvar sériového čísla „%s“ neobsahuje žiadny zástupný znak (x, 9, A).",
                    product.serial_format,
                ))


class ProductSerialKitComponent(models.Model):
    _name = "product.serial.kit.component"
    _description = "Komponent sady SN"
    _order = "sequence, id"

    product_tmpl_id = fields.Many2one(
        "product.template", required=True, ondelete="cascade", index=True
    )
    sequence = fields.Integer(default=10)
    code = fields.Char("Číslo produktu", required=True)
    name = fields.Char("Názov")

    _code_uniq = models.Constraint(
        "UNIQUE (product_tmpl_id, code)",
        "Číslo produktu v sade musí byť jedinečné.",
    )

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("code"):
                vals["code"] = vals["code"].strip()
        return super().create(vals_list)

    def write(self, vals):
        if vals.get("code"):
            vals["code"] = vals["code"].strip()
        return super().write(vals)
