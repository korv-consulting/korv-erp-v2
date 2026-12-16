FROM odoo:17.0 AS production

COPY --chown=odoo:odoo custom_addons/ /mnt/extra-addons/