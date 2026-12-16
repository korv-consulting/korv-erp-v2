# Run inside an Odoo shell ON A TEST COPY. Read-only, prints potential matches.
from collections import defaultdict
import re
buckets=defaultdict(list)
for p in env['res.partner'].with_context(active_test=False).search([('is_company','=',True)]):
    for key in ('nui','rccm','email','name'):
        value=re.sub(r'\s+','',p[key] or '').upper() if key in ('nui','rccm') else (p[key] or '').strip().casefold()
        if value:
            buckets[(key,value)].append((p.id,p.display_name,p.company_id.display_name or 'Partagé',p.active))
for (key,value),rows in sorted(buckets.items()):
    if len(rows)>1:
        print(key, value, rows)
# Do not auto-merge. Review contacts, invoices, opportunities, and external IDs before using native merge.
