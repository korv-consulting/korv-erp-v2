# KORV ERP V5.1.1 — Installation et recette métier

**Odoo 17 Community | KORV Consulting Africa | Version de recette consolidée**

Ce livrable reprend le projet complet V5.1 (19 modules), ses optimisations achats MAD, pointages, avances, facturation et droits métier. Il ajoute un jeu de recette construit autour des comptes TAM, SCS, ALID INDUSTRIES et OCP, un précontrôle, une vérification automatique et deux corrections de pointage. Il ne constitue pas une version certifiée pour la production.

## 1. Choisir l'environnement de recette

| Version | Projet Docker | Port local | Données |
|---|---|---:|---|
| V4 | Projet existant | 8069 | Conservées |
| V5 | Projet existant | 8070 | Conservées |
| V5.1 | `korv_erp_v51` | 8071 | Conservées |
| V5.1.1 | `korv_erp_v511` | **8072** | Nouveaux volumes PostgreSQL et Odoo |

Le projet Compose V5.1.1 utilise des volumes distincts et ne publie Odoo que sur l'interface locale 127.0.0.1. Les anciennes installations ne sont ni supprimées ni mises à jour automatiquement.

Deux bases distinctes peuvent être créées dans la V5.1.1 :
- `korv_recette_metier` : comptes réels, valeurs documentées et opérations de simulation (recommandé en premier).
- `korv_demo` : jeu entièrement fictif V5.1, facultatif.

**Ne jamais lancer un chargeur de recette sur une base réelle.** Ne pas envoyer de documents ni procéder à des paiements réels. Le chargeur métier refuse une base d'un autre nom, un serveur SMTP actif ou une base déjà peuplée sans marqueur de recette. Ces contrôles ne remplacent pas l'isolation de l'environnement.

## 2. Installation depuis zéro sur Mac

### 2.1 Démarrer Docker Desktop

Depuis le Terminal :

```bash
open -a Docker
docker info
```

Si Docker n'est pas encore prêt, attendre que Docker Desktop indique que le moteur est démarré, puis relancer `docker info`. Conserver l'installation Docker Desktop compatible avec le processeur du Mac.

### 2.2 Décompresser le projet

Télécharger `KORV_ERP_V5_1_1_Odoo17.zip`, puis décompresser dans Téléchargements. Depuis le Terminal :

```bash
cd ~/Downloads/KORV_ERP_V5_1_1_Odoo17
ls -la
```

Vérifier la présence de `compose.yaml`, `custom_addons`, `scripts` et `fixtures/metier`.

### 2.3 Vérifier les fichiers (optionnel)

```bash
python3 scripts/check_static.py
python3 scripts/check_fixture.py
```

Résultats attendus : `PASS`, puis `PASS FIXTURE`. Ces contrôles ne nécessitent pas Docker. La validation JS est ignorée si Node.js est absent; les fichiers JS ont été vérifiés dans l'environnement de livraison.

### 2.4 Démarrer Odoo et PostgreSQL

```bash
bash scripts/start.sh
docker compose ps
```

Le script crée `.env` avec un mot de passe PostgreSQL aléatoire **uniquement s'il n'existe pas**, puis lance les services. Le port par défaut est 8072. Conserver `.env` avec les volumes : ne pas recréer le mot de passe après initialisation PostgreSQL.

Si Odoo ne démarre pas :

```bash
docker compose ps -a
docker compose logs --tail=150 odoo
```

### 2.5 Créer la base métier

Ouvrir manuellement dans Chrome :

`http://127.0.0.1:8072/web/database/manager`

Choisir **Create Database**. Sécuriser le mot de passe maître Odoo, puis saisir :

| Champ | Valeur |
|---|---|
| Database Name | `korv_recette_metier` |
| Email | Email administrateur de test |
| Password | Mot de passe administrateur de votre choix |
| Language | French / Français |
| Country | Cameroon / Cameroun |
| Demo data | Décoché |

Le jeu de recette KORV remplace les données de démonstration natives. Ne pas saisir de vraies informations bancaires ni configurer un serveur SMTP dans cette base.

### 2.6 Installer les modules KORV

Depuis le dossier V5.1.1 :

```bash
bash scripts/install_recette.sh korv_recette_metier
```

Ce script vérifie que la base Odoo existe, arrête temporairement le serveur web du projet, installe `korv_erp` et ses dépendances, puis relance Odoo. Aucune suppression de volume n'est effectuée. Si une erreur se produit, conserver son journal et relancer l'installation après correction. `docker compose up -d odoo` permet de remettre le serveur web en marche si nécessaire.

### 2.7 Charger les données métier

```bash
set -o pipefail
bash scripts/load_recette_metier.sh 2>&1 | tee injection_metier.log
```

Le script demande de définir un mot de passe d'au moins 12 caractères pour les **sept utilisateurs fictifs de recette** (différent du mot de passe administrateur). Il effectue ensuite :
1. précontrôle de la base isolée ;
2. configuration de la société XAF et du journal de ventes ;
3. configuration des profils KORV et comptes de test ;
4. injection transactionnelle des comptes, contrats, documents et scénarios ;
5. vérification des résultats initiaux.

Messages attendus à la fin :

```text
INJECTION METIER TERMINEE — TAM / SCS / ALID INDUSTRIES / OCP
VERIFICATION METIER OK
```

Si une étape échoue, les étapes indépendantes réussies restent enregistrées. Les étapes déjà chargées ne sont pas rejouées; les étapes dépendantes en échec sont signalées. **Ne pas supprimer la base ni les volumes.** Lire les erreurs, corriger la cause et relancer le même chargeur. Le script de configuration des utilisateurs peut réappliquer le mot de passe de recette.

```bash
grep -E 'METIER ECHEC|METIER IGNORE|Traceback|ECART|Error|VERIFICATION METIER' injection_metier.log
tail -100 injection_metier.log
```

Si le plan comptable est absent ou partiellement configuré, accéder à la société et à Facturation > Configuration > Paramètres > Localisation fiscale. Initialiser le plan comptable camerounais, vérifier la devise XAF et un journal de ventes actif. Ne pas effacer d'écritures existantes pour forcer le chargement.

### 2.8 Connexion et contrôles

Ouvrir `http://127.0.0.1:8072/web?db=korv_recette_metier`.

Le nom de la société doit devenir **KORV Consulting Africa — RECETTE**. Actualiser Chrome si les menus précédents restent visibles. Dans le cockpit, choisir la période **01/08/2026 au 31/12/2026** pour les documents historiques ; si le test est effectué après 2026, élargir jusqu'à la date courante pour les opérations générées à la date d'injection.

Le script de vérification peut être relancé seul, avant les modifications manuelles :

```bash
bash scripts/verify_recette_metier.sh
```

Il vérifie les valeurs initiales. Après une facturation, un décaissement, un renouvellement ou toute autre manipulation volontaire, des écarts sont normaux : ne pas les confondre avec une erreur d'injection.

## 3. Données de recette métier

La source structurée est `fixtures/metier/comptes.json`. Les noms commerciaux sont repris, mais les personnes, fournisseurs de simulation, preuves de remise, coordonnées bancaires et paiements de simulation sont fictifs. Aucun nom de MAD, matricule CNPS ni salaire individuel réel n'est inclus. Les références réelles documentées ne sont pas présentées comme des encaissements ou paiements confirmés.

### 3.1 TAM – Tractafric Motors Cameroun SA

| Période | Effectif | Type de données |
|---|---:|---|
| 24/08–22/09/2026 | 25 | Effectif / période communiqués ; pointages simulés |
| 23/09–23/10/2026 | 26 | Effectif communiqué ; bornes et pointages de test, à confirmer |
| 24/10–24/11/2026 | 27 | Effectif et cumuls de paie documentés ; répartition journalière simulée |
| Période courante de test | 27 | CRA supplémentaires pour achats et facturation |

**105 CRA attendus**, dont 78 historiques et 27 supplémentaires. Les 78 CRA historiques totalisent 2 420 lignes journalières. Les affectations des mois précédents utilisent une chronologie synthétique; les personnes réelles et leurs entrées/sorties ne sont pas reconstituées. Le modèle de prix de test est 13 200 FCFA/jour HT, coût direct de base 12 000 FCFA/jour, hors achats et frais additionnels. Ce n'est pas le tarif réel TAM.

Novembre : la table `Paie Novembre` du classeur `Preparation_Paie_Tractafric_Novembre_2026_27_MAD_CORRIGE.xlsx` donne 27 lignes. Le jeu reprend anonymisés les cumuls de présence, d'absence et de HS, sans identité ni correspondance de matricules. Les résultats agrégés sont :

| Contrôle | Attendu |
|---|---:|
| Jours de présence | 551 |
| Jours d'absence | 3 |
| Heures supplémentaires | 237 h |
| Net cible du fichier (référence uniquement, non injecté en paie) | 5 464 039,59 FCFA |
| Présences partielles | 5, 5 et 16 jours |

Les dates et heures de chaque tranche sont reconstruites pour la recette, et les majorations 120/130 % sont illustratives. Les jours ouvrés hors présence/absence des entrées partielles sont marqués **H – Hors période travaillée**, sans quantité facturable. Les HS documentaires ne sont pas automatiquement facturées au client. Les onglets de préparation contiennent des divergences de libellés de personnes incluses/exclues; la table Paie Novembre corrigée sert de référence pour les 27 lignes, pas de preuve définitive de paiement.

**Facture documentaire TAM :** reproduction en brouillon du document `Facture_KORV-TAM-0004_MAD_2026-11.docx`, dont le numéro interne affiché est KORV-TAM-0003.

| Ligne source | FCFA |
|---|---:|
| Mise à disposition / paie et charges | 7 645 803 |
| Provision 13e mois | 588 139 |
| Assurance maladie | 413 100 |
| Régularisation MAD | 429 100 |
| Honoraires de gestion | 807 490 |
| **Somme arithmétique des cinq lignes** | **9 883 632** |
| Total affiché dans le document | 9 295 493 |
| Écart à arbitrer | 588 139 |

L'objet mentionne novembre et 27 MAD, les observations 26 MAD; les libellés de lignes mentionnent octobre et septembre. Le brouillon de recette conserve tous les montants de lignes et expose l'écart, sans correction arbitraire. Il ne doit pas être comptabilisé. Le taux de TVA affiché dans la pièce est reproduit uniquement à des fins documentaires. Une autre facture CRA est créée et comptabilisée pour **trois CRA simulés de septembre**, afin de tester le recouvrement, indépendamment de ce brouillon.

### 3.2 SCS / ALID INDUSTRIES – Recrutement spécialisé

Le document `Facture_Acompte_KORV_SCS_Option_2_Corrigee.pdf` désigne ALID INDUSTRIES comme destinataire. SCS et ALID sont donc deux fiches distinctes; le lien contractuel est à confirmer. Aucune facture au nom de SCS n'est déduite du document ALID.

| Donnée documentée | FCFA |
|---|---:|
| Total prévisionnel | 2 875 000 |
| Acompte FA-2026-12-001 du 09/12/2026 | 700 000 |
| Solde restant à facturer | 2 175 000 |

Une proposition de recette et une reproduction de l'acompte en brouillon sont chargées pour ALID. L'acompte documentaire n'est pas une facture d'acompte native liée à la commande et ne constitue pas une preuve d'encaissement. Pour tester la création native d'un acompte, créer une **autre affaire de simulation** ou annuler au préalable le brouillon de reproduction; ne jamais créer deux factures pour la même opération. Les deux postes et dix candidatures ALID sont fictifs.

### 3.3 OCP – Développement commercial

Le compte est suivi dans le CRM avec le besoin chauffeur/officier de transport et le salaire net mensuel envisagé de **200 000 FCFA**, repris dans la description de l'opportunité (pas comme prix de vente). Trois pistes annexes : cantine, consommables/entretien et événements. Les revenus prévisionnels sont laissés à zéro, aucun prix de vente définitif, contrat signé ni paiement n'étant confirmé. Les trois candidats du mandat chauffeur sont fictifs. La dénomination juridique et les références d'OCP restent à compléter.

### 3.4 Scénarios de simulation complémentaires

| Scénario | Valeur de départ |
|---|---:|
| Achat assurance collectif, 27 lignes | 413 100 FCFA HT (27 × 15 300, répartition de test) |
| EPI, 3 bénéficiaires | 135 000 FCFA HT (3 × 45 000) |
| Visites administratives, 3 bénéficiaires | 60 000 FCFA HT (3 × 20 000) |
| Assurance fournisseur fictive comptabilisée | 413 100 FCFA HT |
| Coûts assurance déjà imputés à 2 CRA | 30 600 FCFA HT |
| Caisse fictive KTM, ouverture | 1 000 000 FCFA |
| Avance effectivement décaissée en simulation | 150 000 FCFA |
| Dépenses justifiées simulées | 90 000 FCFA |
| Restitution simulée | 10 000 FCFA |
| Solde de l'avance à justifier | 50 000 FCFA |
| **Solde caisse initial attendu** | **860 000 FCFA** |
| Exposition estimée des frais de mission non récupérés | 140 000 FCFA |
| Autres avances | 50 000 brouillon ; 75 000 soumise ; 100 000 approuvée |
| Notes de frais internes | 25 000 et 15 000 FCFA, brouillons |
| Recrutement | 3 mandats, 13 candidatures simulées |
| IT | 1 projet interne KORV, 3 tâches, 1 risque |
| Commercial | 7 opportunités, 6 objectifs mensuels simulés |

Tous les montants de cette table sont des scénarios de recette et non des engagements/paiements réels. Le coût assurance de 413 100 FCFA est ancré dans la ligne documentaire, mais sa répartition égale et la commande de la période courante sont fictives. Les autres achats et la caisse ne proviennent pas de justificatifs réels. Les coordonnées bancaires affichées sur les documents sont fictives.

## 4. Utilisateurs et habilitations

| Identifiant | Profil |
|---|---|
| `mad.demo@example.invalid` | Gestionnaire MAD, demandeur d'avances |
| `approb.demo@example.invalid` | Responsable MAD et approbateur |
| `finance.demo@example.invalid` | Finance, caisse, facturation |
| `sales.demo@example.invalid` | Commercial |
| `achats.demo@example.invalid` | Achats |
| `rh.demo@example.invalid` | RH / recrutement |
| `it.demo@example.invalid` | Projets IT |

Mot de passe : celui choisi durant le chargement (le même pour les sept comptes fictifs). Les droits métiers nécessaires sont ajoutés à Administrator dans cette base de recette. La séparation des responsabilités reste active; l'administrateur ne doit pas se substituer à tous les acteurs pour valider une avance. Pour conserver plusieurs sessions distinctes, utiliser des profils Chrome différents ou des navigateurs différents (une fenêtre privée ne constitue pas une session distincte des autres fenêtres privées du même navigateur).

## 5. Parcours de recette recommandés

| N° | Domaine / profil | Actions | Résultat initial ou contrôle |
|---|---|---|---|
| R01 | Administrateur | KORV Business, vérifier navigation, société, devise | MAD & Intérim, Recrutement, RH, Projets & formation, Finance & Achats visibles selon droits |
| R02 | Commercial | Portefeuille clients & prospects; filtrer OCP / TAM | 4 entreprises classifiées; candidats exclus de la vue entreprises |
| R03 | Commercial | Pipeline; ouvrir OCP, planifier une action | 4 pistes OCP, pas de CA artificiel; salaire net dans description |
| R04 | Commercial | Créer un document rapide; nouvelle proposition OCP | Devis/proposition en brouillon, hypothèses de prix de test explicitement signalées |
| R05 | Commercial / Finance | ALID : proposition existante et brouillon acompte | 2 875 000 et 700 000; solde documentaire 2 175 000; ne pas doubler les factures |
| R06 | Responsable MAD | CRA, filtrer client TAM et dates 24/10–24/11 | 27 CRA validés en simulation, libellé novembre 2026 |
| R07 | Responsable MAD | Export CRA collectif PDF et Excel (même client/période) | 27 lignes synthétiques, 551 jours, 3 absences, 237 h HS; détail journalier et annexe HS dans Excel |
| R08 | Gestionnaire MAD | Pointage journalier, ouvrir une ligne hors période | Statut H sans absence ni quantité ni HS; refuser une quantité sur ce statut |
| R09 | Achats | Achats liés aux MAD, assurance | 27 lignes, 413 100 FCFA HT, fiches actives de simulation |
| R10 | Achats | Nouvel achat collectif, sélectionner quelques MAD | Nouvelle commande brouillon, une ligne par bénéficiaire; pas de confirmation automatique |
| R11 | Achats / MAD | Confirmer commande EPI fictive, réceptionner dans Inventaire, enregistrer remise et preuve | Fiches réceptionnées puis actives après remise; PDF bon de remise EPI |
| R12 | Achats | Couvertures / renouvellements; préparer renouvellements d'assurance | Commande(s) en brouillon; interdire le second renouvellement de la même fiche |
| R13 | Finance | CRA courant brouillon TAM; importer coûts fournisseurs | 15 300 FCFA sur une affectation non encore imputée; deuxième import de la même ligne refusé |
| R14 | Responsable MAD / Finance | Soumettre et valider un CRA éligible; facturer via CRA à facturer | Facture brouillon native avec frais séparés; même CRA non facturable deux fois |
| R15 | Gestionnaire MAD | Avances de mission, nouvelle demande | Demande en brouillon; soumettre; approbateur reçoit une activité interne |
| R16 | Approbateur | Ouvrir demande soumise; approuver | Approbation par personne différente, bon d'autorisation avant décaissement |
| R17 | Finance | Décaisser une avance approuvée; saisir date effective | Date entre approbation et aujourd'hui, solde disponible, fiche de décaissement après remise |
| R18 | Finance | Trésorerie et caisses; calculer avant de nouveaux mouvements | KTM 860 000, décaissé 150 000, justifié 90 000, restitué 10 000, à justifier 50 000 |
| R19 | Finance | Frais à refacturer, sélectionner la dépense de 90 000 | Facture brouillon native, coût déjà facturé bloqué; pas de paiement réel |
| R20 | Finance | Factures et recouvrement; ouvrir facture CRA de simulation | Créance de simulation non payée; PDF pied de page et compte bancaire fictif |
| R21 | Finance | Notes de frais; consulter les deux brouillons | 25 000 + 15 000, centres de coûts distincts; workflow de remboursement à tester |
| R22 | RH / Recrutement | Mandats ALID/OCP; ouvrir et déplacer un candidat fictif | 3 mandats, 13 candidats; aucune candidature réelle |
| R23 | Projets IT | Projet interne de recette et registre des risques | 3 tâches et 1 risque, aucun contrat IT client inventé |
| R24 | Sécurité | Demandeur tente de s'auto-approuver; finance tente de décaisser sans solde; commercial tente de comptabiliser | Opérations non autorisées refusées; tester avec les vrais profils de recette, pas seulement Administrator |

Le journal KTM est un **compte fictif**. Le calcul du préfinancement actuel reste une estimation de coût non soldé, non une preuve de mouvement bancaire. Après R17–R19, les valeurs initiales de R18 changent; faire R18 en premier si besoin de vérifier exactement le chargement.

## 6. Jeu entièrement fictif (facultatif)

Si vous voulez conserver le scénario générique de la V5.1 en plus du jeu métier, créer une deuxième base `korv_demo` via le gestionnaire de bases (mêmes choix de langue/pays, sans données Odoo natives), puis :

```bash
bash scripts/install_recette.sh korv_demo
bash scripts/load_demo.sh
```

Connexion : `http://127.0.0.1:8072/web?db=korv_demo`. Ne pas exécuter `load_demo.sh` dans la base métier. Les deux bases sont différentes, même si elles utilisent le même port.

## 7. Tests techniques et arrêt

Tests automatiques Odoo (base de test indépendante nommée `korv_tests_v5_...`) :

```bash
set -o pipefail
bash scripts/test_recette.sh 2>&1 | tee validation_odoo.log
```

Contrôler les erreurs, le nombre de tests exécutés et les résultats; un démarrage réussi ne vaut pas validation intégrale. Les tests incluent les modules staffing, pilotage et V5, dont le nouveau statut H et le libellé de période décalée. Les rapports PDF, les droits et la compilation SCSS doivent être testés sous Odoo.

Arrêter proprement **uniquement cette pile** :

```bash
docker compose stop
docker compose ps -a
```

Relancer plus tard :

```bash
bash scripts/start.sh
```

Quitter Docker Desktop après arrêt des autres piles si souhaité. Ne jamais utiliser `docker compose down -v`, `docker volume prune` ou `docker system prune --volumes` si des données doivent être conservées. Pour sauvegarder, utiliser une sauvegarde Odoo complète avec filestore et conserver `.env` dans un emplacement sécurisé. Ne pas importer cette recette dans la production.

## 8. Périmètre et limites de validation

- Code de la V5.1 conservé, corrections V5.1.1 ciblées : nouveau statut H de pointage, libellé du CRA selon le mois de fin de période, chargeur métier, vérificateur, contrôles du jeu de données et isolation Compose.
- Contrôles de syntaxe Python, XML, CSV, JS, manifestes, scripts Bash, intégrité ZIP et cohérence arithmétique des fixtures exécutés hors serveur.
- Aucun serveur Docker/Odoo disponible dans l'environnement de construction : installation réelle, exécution intégrale du chargeur, comptabilité, PDF, tests par rôle et migration restent à valider sur le Mac. Les volumes attendus ne sont pas des résultats constatés après injection.
- Les limites de la V5.1 restent présentes : décaissements partiels au sein d'une même avance, prorata des assurances annuelles, régularisation des avoirs fournisseurs, calcul réglementaire automatique des majorations HS, prévision avancée de trésorerie et navigation latérale permanente ne sont pas entièrement implémentés. La paie camerounaise optionnelle n'est pas certifiée; pas d'import de bulletins ni de virements réels.
- Les paramètres fiscaux, comptables et de rémunération doivent être validés par les personnes habilitées avant toute reprise réelle. Les sources TAM présentent les écarts détaillés au §3.1, et le prix/contrat OCP ainsi que la relation SCS/ALID restent à confirmer.
