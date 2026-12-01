/**
 * Sada SN – skenovanie do zoznamu SN v okne „Zadať SN“.
 *
 * Enter v stĺpci „Číslo produktu“ presunie kurzor na „Sériové číslo“ (ako Tab).
 * Enter v „Sériové číslo“ ostáva štandardný – nový riadok s kurzorom na „Číslo produktu“.
 * Postup skenerom: kód → Enter → SN → Enter → kód → …
 *
 * Platí len pre pole delivery_serial_ids (iné zoznamy v Odoo sa nemenia).
 */
import { patch } from "@web/core/utils/patch";
import { ListRenderer } from "@web/views/list/list_renderer";

patch(ListRenderer.prototype, {
    applyCellKeydownEditModeStayOnRow(hotkey, cell, group, record) {
        if (
            hotkey === "enter" &&
            cell.getAttribute("name") === "component_code" &&
            cell.closest(".o_field_widget[name='delivery_serial_ids']")
        ) {
            const toFocus = this.findNextFocusableOnRow(cell.parentElement, cell);
            if (toFocus) {
                this.focus(toFocus);
                return true;
            }
        }
        return super.applyCellKeydownEditModeStayOnRow(...arguments);
    },
});
