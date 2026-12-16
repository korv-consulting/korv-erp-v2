from odoo import api, models, fields, _
from odoo.exceptions import ValidationError
import re

class ResPartner(models.Model):
    _inherit = 'res.partner'

    rccm = fields.Char(string="RCCM", help="This field stores the RCCM / SIREN number of the company.", tracking=True)
    nui = fields.Char(string="NUI", help="This field stores the NUI number of the company.", tracking=True)

    department_id = fields.Many2one('hr.department', string="Département assigné", tracking=True)

    employee_id = fields.Many2one('hr.employee', string="Employé assigné", domain="[('department_id', '=', department_id)]", tracking=True)

    activity_area_id = fields.Many2one('crm.activity_area', string="Secteur d'activité", tracking=True)

    company_size_id = fields.Many2one('crm.company_size', string="Taille de l'entreprise", tracking=True)

    # Conserver les types d’adresse natifs Odoo (dont les adresses privées).

    @api.constrains('nui','rccm','is_company','company_id')
    def _korv_check_registered_identity(self):
        for partner in self.filtered('is_company'):
            for field in ('nui','rccm'):
                value=re.sub(r'\s+','',partner[field] or '').upper()
                if not value:
                    continue
                # Identifier, not company name, is the blocking key. The only possible field names are above.
                self.env.cr.execute('SELECT pg_advisory_xact_lock(hashtext(%s))', ['KORV:'+field+':'+value])
                self.flush_model(['is_company','company_id',field])
                self.env.cr.execute(f"""SELECT id FROM res_partner WHERE id != %s AND is_company
                     AND (company_id IS NULL OR %s IS NULL OR company_id=%s)
                     AND upper(regexp_replace(coalesce({field},''),'[[:space:]]+','','g'))=%s LIMIT 1""",
                     [partner.id,partner.company_id.id or None,partner.company_id.id or None,value])
                if self.env.cr.fetchone():
                    raise ValidationError(_('Identifiant %s déjà utilisé sur une société. Recherchez la fiche existante (y compris les archives).') % field.upper())
