#!/usr/bin/env python3
"""Contrôles du jeu de données hors Odoo : aucun accès à la base."""
import json
from datetime import date,timedelta
from pathlib import Path
from decimal import Decimal

f=json.loads((Path(__file__).resolve().parents[1]/'fixtures/metier/comptes.json').read_text(encoding='utf-8'),parse_float=Decimal)
checks=[]
def check(label, actual, expected):
    ok=actual==expected
    checks.append(ok)
    print(('PASS' if ok else 'FAIL'),label,'— constaté :',actual,'; attendu :',expected)

check('Comptes', sorted(f['comptes']), ['ALID','OCP','SCS','TAM'])
periods=f['tam_periodes']; check('Effectifs historiques', [p['effectif'] for p in periods], [25,26,27])
check('CRA historiques', sum(p['effectif'] for p in periods),78)
check('Pointages historiques à générer',sum(p['effectif']*((date.fromisoformat(p['fin'])-date.fromisoformat(p['debut'])).days+1) for p in periods),2420)
check('Périodes historiques non chevauchantes',all(date.fromisoformat(a['fin'])<date.fromisoformat(b['debut']) for a,b in zip(periods,periods[1:])),True)
r=f['tam_pointage_novembre'];lines=r['lignes'];check('Identifiants anonymes uniques',len({x['mad'] for x in lines}),27)
check('Présences novembre',sum(x['presence'] for x in lines),551)
check('Absences novembre',sum(x['absence'] for x in lines),3)
check('HS novembre',sum(x['hs'] for x in lines),237)
check('3 entrées partielles de test',sorted(x['presence'] for x in lines if x['presence']+x['absence']<r['jours_reference']),[5,5,16])
start=date.fromisoformat(periods[-1]['debut']);end=date.fromisoformat(periods[-1]['fin']);weekdays=sum((start+timedelta(days=i)).weekday()<5 for i in range((end-start).days+1))
check('Jours ouvrés de la grille de novembre',weekdays,r['jours_reference'])
check('Ventilation journalière réalisable',all(x['presence']+x['absence']<=weekdays and x['hs']<=3*x['presence'] for x in lines),True)
tam=f['tam_document'];check('Somme des lignes TAM',sum(x['montant'] for x in tam['lignes']),tam['total_lignes'])
check('Écart TAM préservé (document non validé)',tam['total_lignes']-tam['total_affiche'],tam['ecart'])
alid=f['scs_alid_document'];check('Solde documentaire ALID',alid['total_previsionnel']-alid['acompte'],alid['solde'])
s=f['simulation'];check('Assurance 27 MAD simulée',27*s['assurance_unitaire'],413100)
check('Solde caisse simulation',s['caisse_initiale']-s['avances'][-1]+s['restitution'],s['solde_caisse_attendu'])
check('Solde avance simulation',s['avances'][-1]-s['depense_justifiee']-s['restitution'],s['solde_avance_attendu'])
print('PASS FIXTURE' if all(checks) else 'FAIL FIXTURE')
raise SystemExit(0 if all(checks) else 1)
