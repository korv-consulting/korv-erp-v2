"""Initialise les délais de relance par étape à partir de l'ancien paramétrage codé en dur."""
import unicodedata


def _norm(name):
    name = unicodedata.normalize('NFKD', name or '').encode('ascii', 'ignore').decode()
    return name.strip().lower()


DELAYS = {'lead': 14, 'prospect': 14, 'opportunite': 30, 'approved': 0, 'won': 0, 'gagne': 0}


def migrate(cr, version):
    cr.execute("SELECT id, name FROM crm_stage")
    for stage_id, name in cr.fetchall():
        label = name.get('fr_FR') or name.get('en_US') if isinstance(name, dict) else name
        key = _norm(label)
        if key in DELAYS:
            cr.execute("UPDATE crm_stage SET korv_reminder_days = %s WHERE id = %s", (DELAYS[key], stage_id))
        if key in ('opportunite', 'approved', 'won', 'gagne'):
            cr.execute("UPDATE crm_stage SET korv_require_amount = TRUE WHERE id = %s", (stage_id,))
