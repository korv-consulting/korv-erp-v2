# KORV ERP V5.1 — Installation, démo et recette

**Version candidate Odoo 17 Community.** Code source complet, non certifié production. Les contrôles statiques ont été exécutés ; les tests d’intégration Odoo ne l’ont pas été dans l’environnement de construction. Le port 8072 et le projet Compose `korv_erp_v511` isolent cette version de V4 et V5.

## 1. Démarrage Mac

1. Ouvrir Docker Desktop et attendre que son moteur soit opérationnel.
2. Décompresser le ZIP dans un nouveau dossier `KORV_ERP_V5_1_1_Odoo17`.
3. Dans le Terminal :

```bash
cd ~/Downloads/KORV_ERP_V5_1_1_Odoo17
bash scripts/start.sh
```

Le script crée `.env` uniquement s’il est absent, puis démarre PostgreSQL et Odoo. Ne pas supprimer ni recréer `.env` si un volume PostgreSQL existe. Ouvrir manuellement `http://127.0.0.1:8072/web/database/manager`. Configurer un mot de passe maître Odoo robuste et créer **korv_demo** (français, Cameroun, sans les données de démonstration natives). Choisir un mot de passe administrateur distinct. Puis :

```bash
bash scripts/install_recette.sh korv_demo
bash scripts/load_demo.sh
```

Le chargement demande un mot de passe local de test (12 caractères minimum) pour les sept utilisateurs fictifs ; il ne modifie pas le mot de passe de l’administrateur. Il initialise la société et les journaux si nécessaire. Si une comptabilité partielle existe, il s’arrête plutôt que d’écraser des comptes. Configurer la société Cameroun/XAF et la localisation comptable depuis Odoo, puis relancer. Les marqueurs empêchent la répétition des étapes terminées. Les étapes nouvelles V5.1 ont des transactions indépendantes ; toute erreur est affichée et l’ancienne démo reste disponible. Ne jamais utiliser un jeu DEMO dans une base réelle. Aucun envoi réel, aucune signature réelle, aucune connexion à une banque.

Connexion : `http://127.0.0.1:8072/web?db=korv_demo`. Actualiser avec Cmd+Shift+R, puis choisir la société et les six derniers mois.

Pour les PDF, le chargeur configure l’URL interne de rendu (`report.url=http://127.0.0.1:8069`), nécessaire à wkhtmltopdf dans Docker pour charger les styles et images. Le logo, les couleurs et l’en-tête/pied de page communs se règlent dans **Paramètres > Sociétés > Configurer la mise en page du document**. Ce réglage ne redessine pas le contenu des rapports personnalisés : leur présentation dépend aussi de leur modèle QWeb.

## 2. Comptes de recette

Tous les comptes ci-dessous utilisent le mot de passe de test choisi pendant `load_demo.sh` (et non celui d’Administrator). Utiliser une fenêtre privée distincte par rôle. Ne pas exposer cette pile sur Internet. Le script ajoute les droits KORV au compte administrateur de test. Les utilisateurs sont limités à la société de la démo.

| Identifiant | Rôle | Test |
|---|---|---|
| `mad.demo@example.invalid` | Gestionnaire MAD | Demander une avance, pointage, achats MAD |
| `approb.demo@example.invalid` | Responsable MAD | Approuver, contrôler CRA, renouveler |
| `finance.demo@example.invalid` | Finance / caisse | Décaisser, justifier, facturer, imputer achats |
| `sales.demo@example.invalid` | Commercial | CRM, devis, proposition/proforma |
| `achats.demo@example.invalid` | Achats | Achat collectif, réception, couvertures |
| `rh.demo@example.invalid` | RH / recrutement | Employés, candidatures |
| `it.demo@example.invalid` | Projets IT | Projets et risques |

## 3. Données de démonstration

Jeu hérité : 32 entreprises commerciales, contacts, 30 opportunités, 15 devis/commandes, 9 factures visées, 12 consultants et missions, 60 CRA, 4 projets, 4 mandats, 20 candidats. Les scripts affichent les créations réelles ; la facturation dépend de la comptabilité. Extension V5 : catalogue, couvertures, objectifs, pointages détaillés, HS, avances en brouillon. Extension V5.1 : 7 utilisateurs de recette, 3 MAD V51 sur un contrat client exclusif CRA, 3 CRA détaillés, 1 commande assurance de 3 lignes (45 000 FCFA HT), 1 commande EPI de 2 lignes (90 000 FCFA HT) à confirmer et réceptionner, facture fournisseur assurance et 2 CRA validés avec coûts, 4 avances de statuts distincts.

La caisse fictive part de 1 000 000 FCFA. Une avance de 150 000 FCFA est décaissée, 90 000 justifiés, 10 000 restitués : solde attendu 860 000 FCFA, reste à justifier 50 000 FCFA. La facture fournisseur/les écritures sont générées uniquement dans `korv_demo`. Le compte bancaire du PDF est fictif et marqué « NE PAS PAYER ». Les taux de TVA et HS sont des hypothèses de démonstration, pas les paramètres fiscaux ou sociaux réels de KORV.

## 4. Parcours commercial

Commercial > Portefeuille : entreprises séparées des candidats. Créer une entreprise, la qualifier, créer une opportunité, planifier une activité. Utiliser **Créer un document rapide**, sélectionner le client, le type, les prestations et les conditions. Contrôler le document brouillon puis imprimer le devis ou la proposition/proforma. Facture directe réservée au profil Finance et hors circuit CRA. Vérifier les lignes de catalogue, conditions de paiement et taxes. Dans la société, configurer les domaines d’intervention et le compte bancaire de règlement pour le rapport PDF. Ne pas entrer de vraies coordonnées bancaires dans la démo.

## 5. Achat collectif MAD (nouveau)

MAD & Intérim ou Finance & Achats > **Nouvel achat collectif MAD**. Disponible aussi depuis le client et la mission. Choisir client, fournisseur, article, catégorie, prix, quantité et dates ; sélectionner tous les MAD actifs ou une liste de MAD. Choisir traitement inclus, séparément refacturable ou interne. Pour assurance : renseigner période, fréquence mensuelle/annuelle et fiches de suivi ; cocher la préparation automatique uniquement si souhaitée.

- Exemple : client Atlas Logistique, 3 MAD V51, assurance 15 000 FCFA, quantité 1. Total indicatif 45 000 FCFA HT.
- Préparer la commande : une RFQ native avec une ligne par MAD. Le même assistant ne crée pas une deuxième commande s’il est validé deux fois. Vérifier le prix, les taxes, puis confirmer dans Achats.
- Pour une prestation (assurance/examen), constater la réception en renseignant la quantité reçue. Pour EPI physique, traiter la réception dans Inventaire. Le bouton **Synchroniser couvertures MAD** permet un contrôle manuel. La fiche de couverture est générée ou mise à jour après réception complète, pas après le simple brouillon.
- La réception par KORV ne vaut pas remise au MAD. Dans Couvertures et EPI, imprimer **Bon de remise EPI**, enregistrer la date effective, signature capturée ou bon signé numérisé, puis Confirmer la remise. Les preuves sont verrouillées une fois en vigueur. Ne pas joindre de dossier médical ni de résultats d’examens ; suivi administratif uniquement.
- Dans la fiche MAD/affectation : **Historique achats MAD** / **Achats du MAD** affiche les commandes, quantités, montants et états. Accessible aux profils achats habilités.

### Renouvellements

MAD & Intérim > **Renouvellements à traiter**. Fiches actives ou reçues arrivant à échéance dans 30 jours (y compris les retards). Sur une fiche en vigueur avec achat lié, date et fréquence, bouton **Préparer le renouvellement**. Dans la liste, sélectionner plusieurs fiches puis **Préparer les renouvellements sélectionnés** : RFQ groupées par société, client, fournisseur et date. Une seule fiche de renouvellement par ancienne fiche (clé unique). Une commande annulée nécessite une reprise contrôlée, pas une duplication aveugle.

Option planifiée : renseigner le responsable habilité, cocher préparation automatique pour les fiches concernées, puis activer dans Paramètres techniques > Actions planifiées `KORV : alertes de renouvellement MAD`. La tâche quotidienne crée une activité interne par échéance et prépare des commandes **en brouillon** seulement pour les fiches opt-in. Elle ne confirme ni ne paie. La tâche est désactivée par défaut et à tester manuellement sur la démo avant activation.

## 6. Coût fournisseur et facture CRA

Le coût est pris sur une ligne **positive de facture fournisseur comptabilisée**, liée à une commande affectée au même MAD, dans la devise société et à une date appartenant à la période du CRA. L'imputation porte sur la ligne HT entière ; pas de TVA non récupérable, de prorata annuel, de change ni d'avoir automatique. Le coût unitaire de la mission doit exclure les achats que vous imputez séparément.

1. Dans Finance > Achats, ouvrir la commande assurance V51 et contrôler la facture fournisseur comptabilisée.
2. Ouvrir le CRA en brouillon du troisième MAD V51. Le profil Finance peut cliquer **Importer les achats comptabilisés de la période**, confirmer que les coûts ne sont pas déjà inclus dans le tarif/coût unitaire ou les frais manuels. Les lignes déjà imputées sont exclues.
3. Contrôler `Achats MAD (coût HT additionnel)`, `Achats à refacturer HT`, marge et montant total. Un coût inclus/interne augmente seulement le coût direct ; un coût séparé ajoute aussi une ligne de facturation. L’article de refacturation doit être configuré dans Société > Trésorerie KORV. Une ligne fournisseur ne peut être imputée deux fois. Les coûts sont figés au-delà du brouillon ; correction avant facturation selon le workflow de réouverture.
4. Soumettre puis valider avec le responsable MAD. Finance génère une facture brouillon depuis les CRA validés de même commande et période. Vérifier taxes, montants et lignes de frais ; un CRA déjà facturé ne peut pas être facturé à nouveau par ce circuit.
5. Exporter le CRA collectif Excel/PDF depuis les actions sur une sélection validée (même client/période/société). Les fichiers client n’exposent pas les salaires, coûts internes ou marges. La démo possède 2 CRA détaillés validés si le scénario facture fournisseur a réussi.

Les dépenses d'avance de mission suivent leur circuit existant de justification/refacturation ; ne pas les ressaisir dans les achats ou frais manuels CRA. Les factures fournisseurs liées à un CRA sont protégées contre des modifications structurelles ; les régularisations/avoirs nécessitent une procédure comptable contrôlée. La refacturation par ce circuit est au réel HT, sans majoration automatique.

## 7. Avances MAD et trésorerie

- Connecté comme `mad.demo`, MAD & Intérim > Demandes et avances de mission, ouvrir une demande brouillon ou créer une nouvelle. Soumettre. Une activité interne peut être créée pour l'approbateur désigné.
- Connecté comme `approb.demo`, approuver. Télécharger l'**Autorisation PDF (non décaissée)** si utile : ce n'est pas un reçu.
- Connecté comme `finance.demo`, renseigner la date effective après approbation, au plus tard aujourd'hui ; préciser le motif si saisie différée. Choisir le journal de caisse, la référence et confirmer le décaissement réel. Le journal et la disponibilité sont contrôlés, l'écriture native est comptabilisée, la date d'enregistrement et l'utilisateur sont conservés. Une période verrouillée ne doit pas être contournée. Ne pas simuler une signature réelle.
- Imprimer le bon, déposer une preuve ou enregistrer une signature puis constater réception. Enregistrer les dépenses justifiées et reliquats restitués ; la finance comptabilise chaque opération. Clôturer seulement quand le solde est nul. Les frais refacturables peuvent être transformés en facture brouillon, sans doublon par ce circuit.
- Finance > Trésorerie et caisses : choisir la société et la date, calculer. Le solde comptable de caisse est historique ; l'exposition sur factures non soldées est une estimation actuelle, pas un rapprochement bancaire.
- Paramètres > Société > Trésorerie KORV : mode standard (3 personnes), ou simplifié (approbateur et caissier peuvent être la même personne, jamais le demandeur) avec plafond facultatif. Au-delà du plafond, mode standard exigé. Configurer aussi les destinataires des activités. En démo, le mode standard est activé et le plafond illustratif est 100 000 FCFA. Les décaissements partiels ne sont pas gérés par une même avance : créer une demande complémentaire séparée. Les avances historiques antérieures à l'approbation exigent une régularisation dédiée non automatisée.

## 8. Recette et vérifications

```bash
python3 scripts/check_static.py
bash scripts/test_recette.sh 2>&1 | tee validation_odoo.log
```

Le script de test crée une nouvelle base `korv_tests_v5_<horodatage>` sans toucher à la démo. Le code de sortie et le journal doivent être examinés (aucune affirmation de succès avant exécution). Vérifier notamment : refus d'auto-approbation, date future, solde insuffisant, accès par rôle, isolation multi-sociétés, EPI non signé, renouvellement en double, imputation en double, exactitude des marges et taxes, rendu PDF, CRA et facture. Compléter les tests manuels de la V4 (`RECETTE.md`).

## 9. Arrêter, redémarrer, migrer

```bash
docker compose stop
# Pour redémarrer, même .env et mêmes volumes :
docker compose up -d
```

Pour arrêter tous les conteneurs Docker du Mac : `docker ps -q | xargs -r docker stop` (sur les systèmes sans `-r`, `docker ps -q | xargs docker stop` peut afficher une erreur si aucun conteneur ne tourne). Puis `osascript -e 'quit app "Docker"'`. Ne pas supprimer de volume. La V5.1 est une installation neuve indépendante : V4/V5 conservées. Pour migrer, sauvegarder la base source au format ZIP avec filestore, restaurer une copie dans cette pile et tester `upgrade_recette.sh --copie-restauree` ; le chemin de migration n'a pas été exécuté ici, des données existantes en doublon ou des EPI anciens sans preuve doivent être audités. Ne pas charger des données fictives dans une copie qui contient des données de production.

## 10. Hors périmètre validé

Les tests Odoo réels, la compilation des assets et les rapports PDF doivent être exécutés sur Mac. Le moteur de paie Cameroun reste optionnel et non certifié. Calcul automatique des tranches légales HS, amortissement/prorata des achats annuels, traitement des avoirs fournisseurs, prévision de trésorerie avancée, décaissements partiels dans une même avance, budgets bloquants, intégration Sage/KORV Work et navigation latérale permanente restent à compléter. Les modules natifs sont conservés pour éviter une comptabilité ou un stock parallèle.
