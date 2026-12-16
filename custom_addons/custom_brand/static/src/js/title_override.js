/** @odoo-module **/

import { WebClient } from "@web/webclient/webclient";
import { patch } from "@web/core/utils/patch";

patch(WebClient.prototype, {
    setup() {
        super.setup();
        // Remplace l'élément de base "Odoo" par votre titre personnalisé "KORV"
        this.title.setParts({ zopenerp: "KORV ERP" });
    }
});
