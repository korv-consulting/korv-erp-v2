# Plan de recette avant production

**Critère de GO :** installation et upgrade sans erreur, aucun test bloquant, chiffres rapprochés avec les sources, droits testés avec de vrais comptes non administrateurs, impressions et parcours métiers acceptés par les responsables. Ce document est une liste de tests à exécuter, pas un procès-verbal de recette déjà effectué.

| ID | Scénario | Résultat attendu | Bloquant |
|---|---|---|---|
| R01 | Installation propre `korv_erp` sur Odoo 17 + assets compilés | Toutes les apps installées, écran Cockpit sans erreur JS | Oui |
| R02 | Upgrade d'une copie de la base initiale, rapprochement avant/après | Identifiants contacts/commandes/factures, soldes et rapports préservés | Oui |
| R03 | Deux sociétés France EUR / Afrique XAF et comptes distincts | Filtre société et montants corrects, refus RPC société interdite | Oui |
| R04 | Commercial personnel vs responsable | Le premier ne voit pas le pipeline d'un autre selon règles Odoo ; responsable voit équipe | Oui |
| R05 | Commercial appelle RPC dashboard finance/CRA | Pas d'exposition des KPI financiers non autorisés, actions refusées | Oui |
| R06 | Doublon NUI/RCCM sur entreprise, import et entreprise archivée | Création refusée dans périmètre ; noms/emails similaires avertis | Oui |
| R07 | Créer opportunité, relance, devis, confirmer | Pas de ressaisie de client, activité native, devis relié | Oui |
| R08 | Motif de perte, prochaine action | Historique conservé, pas de deuxième tâche pour même action | Non |
| R09 | Objectif mensuel et commandes confirmées | Une cible par commercial/mois/société, réalisé HT correct | Oui |
| R10 | Créer mission, salarié d'une autre société, devise incohérente | Refus des références incompatibles | Oui |
| R11 | Générer les CRA deux fois, période chevauchante | Pas de deuxième CRA pour même période ; chevauchement refusé | Oui |
| R12 | CRA standard mois, décalé, jours, heures et frais | Quantité prévue distincte du réalisé ; montant et coût contrôlés | Oui |
| R13 | Gestionnaire valide via RPC, manager valide via UI | Gestionnaire refusé, manager valide après soumission | Oui |
| R14 | CRA validé modifié / lien facture forcé par RPC | Refus ; retour brouillon selon habilitation | Oui |
| R15 | Commande CRA : essayer facture standard et acompte | Facturation standard refusée | Oui |
| R16 | Facturer CRA validés de même commande/période avec finance | Une facture brouillon groupée, taxes/conditions/identités correctes, liens présents | Oui |
| R17 | Deux utilisateurs facturent même CRA simultanément | Une seule facture liée ; deuxième action rejetée/rejouée sans doublon | Oui |
| R18 | Annuler facture brouillon et refacturer | CRA revalidé/libéré ; ancienne facture ne peut pas être remise en brouillon | Oui |
| R19 | Modifier HT d'une facture CRA avant comptabilisation | Écart détecté, comptabilisation bloquée | Oui |
| R20 | Avoir, règlement partiel, échéancier, rapprochement | Procédure légale correcte ; solde résiduel exact, pas de réouverture CRA automatique sur avoir | Oui |
| R21 | Recouvrement, promesse de paiement, rappels internes | Pas d'email automatique ; activité sans doublon | Oui |
| R22 | Graphiques, drilldown, date, sélection société et export CSV | Totaux égaux à la liste sous-jacente ; pas de mélange EUR/XAF | Oui |
| R23 | Mandat recrutement avec facture placement et mission | Un seul parcours de facture standard, pas d'employé dupliqué | Oui |
| R24 | Risques IT privés et sociétés distinctes | Respect de la visibilité des projets et société | Oui |
| R25 | Contrôler matricules anciens, salaire net et factures historiques | Correspondance RH approuvée ; salaires nets préservés | Oui |
| R26 | Tests navigateur desktop/mobile, création et recherche | Aucun bouton mort, menus faciles à utiliser | Oui |
| R27 | Activer chaque cron de recette avec compte adapté | Aucun envoi externe ; pas de doublon ; société respectée | Oui si activé |
| R28 | Test de restauration base + filestore + addons | Retour à l'état initial possible | Oui |
| R29 | Paie optionnelle, cas comparatifs Sage / expert paie | Validation réglementaire et des cas Tractafric avant toute utilisation | Oui si activée |

### Données de contrôle Tractafric

Tester une période réellement clôturée, avec des données anonymisées de pointage et de paie. Vérifier au minimum : effectifs, heures normales et supplémentaires, absences, coût chargé, assurance, frais, régularisations, taxes/retenues, facture HT/TTC, solde, marge directe. Ne pas inventer de règle de paie. Faire signer le rapprochement par finance et opérations. Les automatismes spécifiques au barème d'heures supplémentaires et aux retenues camerounaises ne sont pas certifiés dans cette livraison.

### Tests automatisés fournis

`korv_staffing/tests/test_staffing.py`, `korv_pilotage/tests/test_pilotage.py`, `korv_pilotage/tests/test_fusion.py`. Le runner `scripts/test_recette.sh` prépare une base séparée. Les tests de concurrence réelle, performances, compilation des assets et les parcours d'impression doivent être exécutés en plus dans l'environnement cible.

# Recette V5 — complément non exécuté dans l'environnement de livraison

Tester sur `korv_demo` isolée, avec des profils différents et une deuxième société fictive. Pour chaque cas noter obtenu / attendu / preuve / anomalie. Un PASS statique ne valide pas les cas ci-dessous.

| Cas | Attendu |
|---|---|
| Installation neuve + chargement demo | Aucun ERROR bloquant, menus V5, données visibles, pas d'écriture sur V4 |
| Accès directs cockpit | Chaque raccourci s'ouvre, aide HTML rendue sans balises brutes |
| Portefeuille | Candidats et comptes personnels exclus ; contacts et sociétés accessibles selon rôle |
| Documents rapides | Devis/proposition/proforma brouillons, taxes correctes, facture directe réservée finance, MAD refusée |
| Objectifs | Commandes HT, opportunités/devis/gains sans doublons, pondérations et rendez-vous attestés |
| Pointage | Jours uniques, heures contrôlées, absence, repos, refus chevauchement HS, aucun changement après validation |
| CRA | Vérifier trois MAD même période ; export PDF/XLSX et annexe HS ; aucune marge ou salaire ; refuser sociétés/clients/périodes mixtes |
| Achats MAD | Assurance, EPI et examen : fournisseur, affectation, réception, facture, échéance, pas de dossier médical |
| Avances | Demandeur A, approbateur B, finance C ; auto-approbation et décaissement sans fonds refusés ; comparer écriture native et caisse |
| Justification | Avance 150 000, frais 120 000, restitution 30 000 : reste 0 ; caisse nette -120 000 |
| Refacturation | Frais justifiés vers facture brouillon ; nouvelle tentative sur même frais refusée ; vérifier paiement partiel et solde comptable |
| Notes de frais | Demande, approbation, justificatif, remboursement, affectation centre de coûts ; pas de doublon avance |
| PDF factures | RIB de la bonne société, mentions, services, taxes, plusieurs pages, avoir, acompte, monnaie |
| Sécurité | Cloisonner sociétés, empêcher modification directe états/signatures, accès fichiers et données RH ; contrôler droits natifs cumulés |
| Migration | Restaurer une copie V4 avec filestore, mise à niveau, comparer comptes/enregistrements avant/après, reprise historiques |

Aucune mise en production ni utilisation de la caisse réelle avant validation comptable, sécurité et tests de bout en bout.
