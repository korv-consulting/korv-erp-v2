## V5.1.1 — Recette métier consolidée

- Isolation Compose `korv_erp_v511`, port 8072; anciennes piles préservées.
- Jeu métier TAM, SCS, ALID INDUSTRIES et OCP avec séparation sources/simulations, cumuls de novembre anonymisés, brouillons documentaires et scénarios financiers fictifs.
- Chargeur métier par étapes, précontrôle, vérification initiale en lecture seule et contrôle hors Odoo des fixtures.
- Statut H (hors période travaillée) dans le CRA, PDF, Excel; impossible de facturer ou d’imputer des HS sur ce statut.
- Libellé de CRA selon mois de fin de période (pointages TAM décalés).
- Guides d’installation et de recette R01–R24; sept profils de test.
- Contrôles statiques exécutés; tests d’intégration Odoo et migration à exécuter.

# V5.1 — consolidation des retours de recette

- Assistant achats MAD collectif depuis Finance, MAD, client et fiche d’affectation ; un RFQ natif, une ligne par MAD.
- Réception complète : création/synchronisation des couvertures ; remise EPI distincte, date et preuve requises, bon PDF et verrouillage de preuve.
- Renouvellement mensuel/annuel, sélection collective, alertes à J-30, préparation automatique optionnelle de RFQ (cron inactif par défaut).
- Historique achats depuis le MAD ; import des coûts HT de lignes fournisseurs comptabilisées dans un CRA brouillon ; clé unique par ligne, séparation des frais inclus et refacturables.
- Droits MAD et trésorerie liés aux profils métiers ; raccourcis ; circuit de décaissement standard ou simplifié avec plafond, date effective, date d’enregistrement, motifs de saisie différée, autorisation PDF, activités internes.
- Port 8071 et volumes indépendants ; sept utilisateurs de recette, caisse fictive et scénarios supplémentaires ; contrôles statiques et tests Odoo à lancer.

Limites : pas d’exécution intégrée Odoo dans cet environnement. Les imputations couvrent une ligne fournisseur entière et HT, dans la devise société ; pas d’étalement annuel automatique, de calcul de TVA non récupérable ni d’avoir automatique. Les décaissements sont entiers ; une avance complémentaire séparée reste possible. Règles légales HS/paie, budgets avancés, trésorerie prévisionnelle et sidebar persistante restent à valider ou compléter.

# V5 — candidate de recette

- Extension `korv_business_v5` : portefeuille, fiche compte, objectifs multi-indicateurs, documents rapides, pointage journalier, détail HS, exports collectifs, avances et justificatifs, trésorerie, achats MAD et notes de frais.
- Menus regroupés et raccourcis, correctifs JS de contexte/navigation/rendu HTML et SCSS plus compact ; pas de sidebar globale persistante.
- Rapport facture natif enrichi par les paramètres société et bancaires ; pas de coordonnées réelles en dur.
- Scripts d’installation isolée sur 8070, chargement de démo, mise à niveau sur copie et tests.
- Limites : validation d’intégration non exécutée, pas de calcul légal automatique HS/paie, pas de valorisation automatique des achats dans CRA, pas de prévision de trésorerie complète, pas de budget ni plafond client automatique, pas de reporting planifié ni de connecteur Sage/KORV Work. Les sessions de formation et dashboards dédiés sont à compléter ; les écrans natifs restent utilisés.

---

# V4 Fusion — décisions de conception

| Source | Retenu | Modification |
|---|---|---|
| Original | 11 addons historiques, factures et contrats | Conserve le socle, le cœur Odoo n'est pas modifié |
| Claude | Staffing, CRA, intercontrat, projets, mandats | Contrôle de société, validation, verrou de facturation, rôles, corrections sécurité |
| Claude | CRM et matricules | Pas de copie large de contacts ; montant natif prioritaire ; ancien matricule conservé en migration |
| Claude | Paie CM | Addon optionnel, base brute confirmée indépendante, calcul légal non validé, Sage maintenu |
| V3 | Pilotage OWL / Chart.js | Un seul modèle de cockpit, sidebar, filtrage cartes, objectifs, échéances 90j, export |
| V3 | Suivi mensuel | Modèle conservé pour historique, nouvelles prestations dans les CRA |
| V3 | Utilisateurs | Administration native + profils métier par groupes, aucune base parallèle |
| V4 | Facturation | Un circuit exclusif par commande, native pour standard, CRA pour staffing, même account.move |
| V4 | Déploiement | Archive complète des extensions, recette Docker, tests et documentation |

## Limites / backlog non inclus

Migration majeure Odoo 18/19 ; intégration Sage et KORV Work ; portail client/collaborateur avancé ; génération IA des propositions ; prévision de trésorerie incluant soldes bancaires, budgets, paie et prévisions commerciales ; approbation hiérarchique dédiée des dépenses ; email automatique de reporting ; refonte de chaque vue native. Les achats, dépenses, congés, CRM, ventes, facturation et projets restent accessibles dans les modules natifs installés. Ces fonctionnalités ne sont pas présentées comme développées spécifiquement en V4.
