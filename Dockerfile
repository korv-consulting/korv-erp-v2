FROM odoo:17.0

COPY --chown=odoo:odoo custom_addons/ /mnt/extra-addons/
