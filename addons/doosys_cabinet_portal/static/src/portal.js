/** Portail cabinet : zone de dépôt (glisser-déposer + photo mobile), envoi automatique.
 *  Odoo 20 : plus de publicWidget (web/legacy) → Interaction (@web/public/interaction). */
import { registry } from "@web/core/registry";
import { Interaction } from "@web/public/interaction";

export class CabinetDropzone extends Interaction {
    static selector = ".o_cab_dropzone";
    dynamicContent = {
        _root: {
            "t-on-dragover.prevent": () => this.el.classList.add("o_cab_dragover"),
            "t-on-dragleave": () => this.el.classList.remove("o_cab_dragover"),
            "t-on-drop.prevent": this.onDrop,
        },
        "input[type=file]": { "t-on-change": this.submit },
        ".o_cab_dropzone_browse": { "t-on-click.prevent": () => this.el.querySelector("input[type=file]").click() },
    };

    onDrop(ev) {
        this.el.classList.remove("o_cab_dragover");
        const input = this.el.querySelector("input[type=file]");
        if (ev.dataTransfer && ev.dataTransfer.files.length) {
            input.files = ev.dataTransfer.files;
            this.submit();
        }
    }

    submit() {
        const form = this.el.closest("form");
        const count = this.el.querySelector("input[type=file]").files.length;
        const label = this.el.querySelector(".o_cab_dropzone_status");
        if (label) {
            label.textContent = count + " fichier(s) en cours d'envoi…";
        }
        form.requestSubmit();
    }
}

registry.category("public.interactions").add("doosys_cabinet_portal.CabinetDropzone", CabinetDropzone);
