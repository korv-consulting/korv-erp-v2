"""Renumérote les matricules en doublon (tous les employés avaient 1000 par défaut)."""


def migrate(cr, version):
    cr.execute("ALTER TABLE hr_employee ADD COLUMN IF NOT EXISTS korv_legacy_matricule integer")
    cr.execute("SELECT COALESCE(MAX(matricule), 999) FROM hr_employee")
    next_number = max(cr.fetchone()[0], 999) + 1
    cr.execute("""
        SELECT id FROM (
            SELECT id, ROW_NUMBER() OVER (PARTITION BY matricule ORDER BY id) AS rn
            FROM hr_employee
        ) t WHERE rn > 1 OR id IN (SELECT id FROM hr_employee WHERE matricule IS NULL OR matricule = 0)
        ORDER BY id
    """)
    for (emp_id,) in cr.fetchall():
        cr.execute("UPDATE hr_employee SET korv_legacy_matricule = matricule, matricule = %s WHERE id = %s", (next_number, emp_id))
        next_number += 1
