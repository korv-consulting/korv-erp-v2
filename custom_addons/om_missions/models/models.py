from odoo import api, models, fields


class MissionTemplate(models.Model):
    _inherit = "product.template"

    description_mission = fields.Html(string="Description de la mission")
    start_date = fields.Date(string="Date de debut")
    end_date = fields.Date(string="Date de fin")
    reference = fields.Char(string="Référence de la mission")
    categorie = fields.Selection(
        [
            ("recruitment", "Recrutement"),
            ("software", "Developpement logiciel"),
            ("outsourcing", "OutSourcing"),
            ("staffing", "Mise à disposition / Intérim"),
            ("payroll", "Externalisation de la paie"),
            ("it_project", "Projet IT au forfait"),
            ("consulting", "Conseil / AMOA"),
            ("training", "Formation"),
        ],
        string="Catégorie de la mission",
    )

    internal_note = fields.Text("Notes internes")

    work_location = fields.Text(string="Lieu de travail")

    # Add a state field to track the mission's progress. This is separate from the sale order's state and can have its own workflow.
    state = fields.Selection(
        [
            ("draft", "Brouillon"),
            ("confirmed", "Confirmée"),
            ("in_progress", "En cours"),
            ("done", "Terminée"),
            ("cancel", "Annulée"),
        ],
        default="draft",
        tracking=True,
        string="Statut",
        group_expand='_read_group_state_ids'
    )

    # client is a required field on the mission, but since we're using delegation inheritance, we can link it to the partner_id field of sale.order.
    # Non obligatoire : un produit "service" générique (jour consultant, frais de
    # recrutement...) n'a pas de client. L'obligation bloquait tout le catalogue.
    partner_id = fields.Many2one("res.partner", string="Client")

    # Use the HR contract type model which exists in the codebase
    contract_type_id = fields.Many2one(
        "hr.contract.type",
        string="Type de contrat",
    )

    # Others
    work_time = fields.Datetime(string="Heure de travail à valider")
    work_conditions = fields.Text(string="Conditions de travail")
    affiliated_site = fields.Text(string="Site de rattachement")

    # We want to keep the existing product types (consu, service, storable) but add a new one for missions. We also set 'service' as the default type for ease of use, but you can choose another default if it makes more sense in your context.
    detailed_type = fields.Selection(default="service")

    # Politique de facturation : on AJOUTE "fin de mission" aux valeurs standard
    # (la redéfinition complète de la sélection cassait les modules sale_*)
    invoice_policy = fields.Selection(
        selection_add=[("postpaid", "A la fin de la mission")],
        ondelete={"postpaid": lambda records: records.write({"invoice_policy": "delivery"})},
    )

    @api.model
    def _read_group_state_ids(self, states, domain, order):
        """ 
        Cette fonction renvoie toutes les clés de la sélection 
        pour forcer l'affichage de toutes les colonnes en Kanban.
        """
        return [key for key, val in type(self).state.selection]

    

