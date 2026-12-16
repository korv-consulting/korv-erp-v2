# Guide utilisateur — KORV Business V4

## 1. Connexion et profils

L'administrateur ouvre **KORV Business > Administration > Utilisateurs et droits**. Dans la fiche native de l'utilisateur, définir sociétés autorisées et société par défaut, puis le ou les profils KORV. Le groupe Administration Odoo reste séparé. Les profils s'appuient sur les groupes natifs Odoo et peuvent s'additionner ; le cumul des droits doit être vérifié. Ne pas attribuer Direction ou Administrateur à tous.

| Profil | Travail quotidien | Droits à contrôler |
|---|---|---|
| Commercial | Clients, opportunités, activités, devis, objectifs personnels | Portefeuille selon règles Ventes |
| Responsable commercial | Pipeline global, objectifs, devis, choix du circuit de facturation | Équipe et société |
| Gestionnaire opérations / MAD | Collaborateurs, missions, CRA | Pas de validation CRA ni création facture ; accès RH natif à limiter selon besoin |
| Responsable opérations / MAD | Missions, validation et réouverture des CRA | Ne facture pas sans profil Finance |
| Finance | Factures, encaissements, recouvrement, CRA en lecture et génération facture | Accès comptable natif ; vérifier journaux et sociétés |
| Recrutement | Mandats, candidats, évaluations | Droits RH recrutement |
| Responsable projets IT | Projets, feuilles de temps, risques, budgets | Visibilité projets selon règles natives |
| Direction | Vue étendue, management et validation | Donne des droits de management, non un profil purement lecteur |
| Administrateur | Utilisateurs, groupes et paramétrage | Réservé IT autorisée |

## 2. Cockpit

Ouvrir **KORV Business > Cockpit**. Sélectionner la société (France ou Afrique), la période, cliquer Actualiser. Les cartes et graphiques sont calculés depuis Odoo, sans données fictives. Les onglets filtrent les cartes/graphes. Cliquer sur un KPI ou une barre/secteur pour voir ses données. Utiliser Exporter les KPI (CSV) pour la réunion hebdomadaire. Les onglets et raccourcis sont soumis aux droits ; un écran vide peut signifier aucun droit ou aucune donnée. La sidebar du cockpit ne remplace pas tous les menus natifs Odoo.

## 3. Commercial

1. Rechercher la société et les contacts avant création. Les NUI et RCCM identiques sont contrôlés, y compris les archives ; noms et emails similaires produisent un avertissement, pas de fusion. Vérifier les doublons avant un import.
2. Ouvrir le pipeline, créer une opportunité, rattacher un client existant, renseigner service, commercial, montant natif prévisionnel, probabilité, date de signature et besoin. Les champs historiques restent consultables. Un devis est créé depuis l'opportunité, pas dans un fichier parallèle.
3. Planifier la prochaine action via l'activité Odoo ; la saisie temporaire « prochaine action / date » est effacée lorsque l'activité a été créée. Les filtres relances échues et sans action permettent de préparer la journée.
4. Gagnée : confirmer le devis selon le processus interne ; Perdue : renseigner le motif et les éléments de perte.
5. Objectifs : le responsable crée un objectif positif par commercial, société et mois (1er du mois). Réalisé = total HT des commandes confirmées, pas CA encaissé. Le cockpit compare objectif et réalisé.

## 4. Opérations et staffing (MAD, intérim, régie IT)

**Référentiel** : employés Odoo, commandes/contrats Odoo, une mission par affectation de consultant, un CRA par période non chevauchante. L'ancien suivi mensuel V3 devient un historique en lecture seule.

1. Créer la commande client dans Ventes ; le responsable commercial définit le circuit « Relevés d'activité (CRA) » pour les contrats de staffing qui doivent être facturés uniquement via CRA, avant toute facture. Ne jamais changer un contrat déjà facturé sans audit.
2. Créer une mission liée à la commande, avec employé, période, unité (jour, heure, mois), tarif, coût direct et article facturé. Vérifier l'unité de mesure du produit et les taxes. Confirmer puis démarrer la mission.
3. Générer les CRA du mois à partir du calendrier ou créer manuellement le CRA avec les dates de pointage contractuelles (ex. du 24 au 24). Pour une période décalée, utiliser la création manuelle et vérifier qu'elle ne chevauche pas un autre relevé. Le calendrier donne le prévu ; la quantité facturable reste à contrôler/saisir, n'est pas automatiquement validée.
4. Saisir quantité facturable, absences, HS, frais refacturables et coût unitaire direct calculé selon vos règles. Les heures supplémentaires et absences ne modifient pas automatiquement le prix : elles doivent être traduites en quantité et montants facturables conformément au contrat. Pour MAD, intégrer charges et assurance dans le coût ou documenter les ajustements. Renseigner la validation client et joindre le CRA signé si disponible.
5. Soumettre puis faire valider par le responsable opérations. Les CRA validés sont gelés ; une correction avant facturation passe par retour en brouillon par un responsable. La finance facture uniquement les CRA validés. Aucune écriture de paie n'est produite.

## 5. Facturation et recouvrement

- **Circuit standard** (recrutement, formation, conseil, forfait…) : devis > commande confirmée > facture native Odoo. Pour les honoraires de recrutement, l'action ouvre la commande liée au mandat ; saisir le bon article et le montant validé, puis utiliser Ventes.
- **Circuit CRA** (MAD, intérim, régie…) : sélectionner les CRA validés d'une même commande et période dans Finance > CRA à facturer, puis Facturer. Une facture brouillon est créée par commande et période sélectionnée. L'identifiant de la commande et des CRA est conservé. La création standard de factures pour cette commande est bloquée. Les factures demeurent dans `account.move` (pas une seconde comptabilité). Les lots peuvent être fractionnés en factures supplémentaires si le contrat le prévoit, mais le même CRA ne peut être facturé deux fois par ce circuit.
- Contrôler client facturé, taxes, retenues locales, conditions de règlement, unité, quantités et montant HT avant comptabilisation. En cas d'écart HT, corriger via annulation/recréation des CRA. Les factures annulées ne peuvent pas être réutilisées. Une facture comptabilisée relève des procédures légales d'avoir/annulation applicables ; l'avoir ne libère pas automatiquement les CRA. Toute correction après comptabilisation doit être validée par la finance.
- Recouvrement : affecter un responsable, promesse de paiement, note et activité interne. Enregistrer et rapprocher les règlements dans Odoo. Le solde vient des écritures comptables, non d'une saisie indépendante.
- Échéances 90 jours : créances et dettes ouvertes comptabilisées par date d'échéance, sans budgets ni soldes de banque futurs ; pas un plan de trésorerie complet.

## 6. Recrutement et projets IT

Créer un mandat sur un poste Odoo et le rattacher au client, à la société et à la commande. Suivre candidats et évaluations dans Odoo. Un candidat retenu pour staffing peut être converti en employé/mission ; contrôler l'employé existant avant création. Un candidat de placement est facturé via le devis/commande, pas par un second moteur.

Pour IT, utiliser le projet Odoo, son budget vendu, les feuilles de temps et le registre des risques. Le coût consommé est issu des feuilles de temps visibles par le manager ; la marge à date est une estimation, non un résultat comptable. Les risques critiques remontent dans le cockpit.

## 7. Cadence de gestion

Chaque commercial maintient ses activités ; la finance contrôle quotidiennement les factures échues ; les opérations contrôlent les CRA en fin de période ; les responsables valident ; la direction exporte le cockpit pour la réunion. Le reporting CSV est manuel ; pas d'email hebdomadaire automatique activé. Les tâches planifiées internes ne doivent être activées qu'après la recette.
