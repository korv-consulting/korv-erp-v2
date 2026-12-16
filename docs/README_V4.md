# KORV Business Suite — V4 Fusion (Odoo 17 Community)

**Livraison de code source pour recette technique et fonctionnelle — 13 décembre 2026.**

## Contenu

Le dossier `custom_addons/` contient l'ensemble des extensions personnalisées, y compris les modules originaux nécessaires aux vues, rapports et dépendances. Il ne faut pas superposer les ZIP V2, V3 ou Claude à cette livraison. Le code du cœur Odoo n'est pas dupliqué. `compose.yaml` permet un environnement isolé sur l'image officielle Odoo 17 Community et PostgreSQL 15. Le dépôt original peut aussi être conservé comme serveur Odoo ; remplacer ses extensions uniquement après sauvegarde et comparaison des personnalisations locales.

## Ce qui a été fusionné

- Socle historique : factures KORV, contrats et SLA, contacts, employés, candidatures, rapports d'entretien et identité graphique.
- Claude : `korv_base`, `korv_staffing`, `korv_project`, gestion du recrutement client, missions individuelles, intercontrat, CRA, génération de brouillons et pilotage des projets. Les améliorations CRM et RH ont été reprises et adaptées.
- V3 : `korv_pilotage`, formulaire opportunité simplifié, contrôle des doublons, recouvrement, interface OWL/Chart.js, groupes utilisateurs.
- V4 : cockpit unique, thème global, sidebar dans le cockpit, navigation filtrée selon droits, objectifs commerciaux mensuels, échéances clients/fournisseurs, export CSV, contrôle des circuits de facturation, cloisonnement des risques et prestations par société.
- Option isolée : `korv_hr_payroll_cm`, moteur de simulation/calcul fourni par Claude et adapté au salaire brut explicite. **Non installé par `korv_erp` ; non certifié.** Conserver Sage Paie en production.

## Installation en recette neuve

Prérequis : Docker Engine avec Compose v2 récent, accès aux images `odoo:17.0` et `postgres:15`. Depuis le dossier décompressé :

```bash
cp .env.example .env
# Renseigner un DB_PASSWORD fort dans .env avant le lancement.
bash scripts/install_recette.sh
```

L'instance écoute sur `127.0.0.1:8069` (ou `ODOO_PORT`). La base `korv_recette` est créée et le méta-module `korv_erp` installe les dépendances. Connectez-vous avec le compte admin initial Odoo, remplacez immédiatement son mot de passe, configurez le mot de passe maître dans une configuration sécurisée et ne publiez pas l'instance de recette sur Internet. La configuration Docker est réservée à une recette locale ; pas de TLS ni de sauvegarde automatisée de production. L'image officielle peut différer du fork original : testez également le code avec votre propre serveur Odoo 17.

```bash
bash scripts/test_recette.sh
```

Cette commande prépare une base séparée `korv_tests` et lance les tests Odoo des modules Staffing et Pilotage. Elle n'a pas été exécutée dans l'environnement de création de ce ZIP.

## Mise à jour d'une instance existante

1. Sauvegarder la base PostgreSQL **et le filestore**, les addons et le fichier de configuration ; tester la restauration. Préserver une copie de l'état original. Ne pas modifier le cœur Odoo.
2. Restaurer la sauvegarde dans une base de recette isolée. Désactiver les emails sortants, crons métier, webhooks et connecteurs de production dans la copie.
3. Comparer les addons locaux avec ceux du ZIP ; conserver une éventuelle personnalisation postérieure à l'archive fournie. Déployer le `custom_addons` V4 dans un répertoire séparé. Le `addons_path` ne doit contenir qu'une version de chaque module.
4. Depuis le serveur original Odoo 17, adapter les chemins et le nom de base. Exécuter d'abord l'upgrade des modules historiques déjà installés, puis installer `korv_erp` :

```bash
./odoo-bin -c /etc/odoo.conf -d korv_recette \
  -u om_crm_contacts,om_employees,om_applicants,om_contracts,om_missions,mission_contract,sla_contract,application_report_system,custom_backend_theme \
  --stop-after-init --without-demo=all
./odoo-bin -c /etc/odoo.conf -d korv_recette \
  -i korv_erp --stop-after-init --without-demo=all
```

Adapter la liste `-u` aux modules installés (ne pas utiliser `-u all` sans audit). Si V3 a déjà été installée, mettre également à jour `korv_pilotage`. Si la version Claude a déjà été installée, ne pas appliquer ces commandes sans audit de migration : le type de modèle de son cockpit et la sémantique du salaire `wage` ont changé. Une compatibilité de menu `korv_dashboard` est fournie mais ne constitue pas une migration complète de base Claude. Les modules `korv_staffing`, `korv_project`, `korv_base` déjà installés doivent être mis à jour en recette. Ne pas désinstaller un module contenant des données pour résoudre une erreur.

5. Suivre `RECETTE.md` et `UTILISATION.md`. Assigner les profils, vérifier les sociétés et la devise XAF/EUR, fiscalités, journaux, séquences, produits, taxes, droits, circuit CRA, et les totaux de contrôle. Tester les exports, les impressions de factures et contrats, puis valider le GO avec IT, finance, RH et direction.
6. Production : arrêter les workers, effectuer une nouvelle sauvegarde, installer la version validée, redémarrer, contrôler les logs, données et droits. Pour revenir en arrière, restaurer **ensemble** base, filestore et addons de la même sauvegarde (ne pas simplement réinstaller un ancien ZIP).

## Points de vigilance

- Aucune migration Odoo 18/19. Odoo 17 est retenu pour la compatibilité avec le code source fourni. Une migration majeure est un chantier distinct.
- L'installation réelle Odoo, la compilation OWL/SCSS dans un navigateur, la recette PostgreSQL et les tests fonctionnels ne sont pas exécutés ici. Le fichier `VALIDATION_STATIQUE.txt` documente les contrôles effectivement effectués. Pas de garantie de production immédiate.
- Les anciens montants CRM sont conservés ; la migration ne recopie `estimated_deal_amount` vers `expected_revenue` que si le montant natif est nul. L'ancien salaire net dans `om_contracts` conserve son sens : aucune migration automatique vers le brut. Si la migration Claude a été exécutée auparavant, faire un audit RH avant toute mise à jour.
- Les matricules historiques en doublon sont renumérotés par le script de migration repris et adapté de Claude ; leur ancienne valeur est stockée dans `korv_legacy_matricule`. Contrôler les correspondances avant validation RH. Aucune fusion automatique des contacts.
- Les crons nouveaux sont désactivés à l'installation ; aucun email commercial ou de recouvrement automatique n'est envoyé. Vérifier également les crons hérités, notamment SLA. Les rappels internes peuvent être activés après configuration des responsables et validation des sociétés.
- La paie camerounaise optionnelle nécessite validation des barèmes et règles par votre responsable paie. Le calcul spécifique des HS, absences, retenues, primes enfants, assurance et régularisations Tractafric reste à valider. Sage demeure la référence.
- Les écritures comptables natives et les factures saisies manuellement restent possibles pour les utilisateurs habilités ; le verrou CRA évite la double facturation par les deux circuits automatisés, mais ne détecte pas automatiquement deux factures manuelles décrivant la même prestation. Procédure de contrôle avant comptabilisation indispensable.
- Les tableaux de bord n'agrègent pas EUR et XAF : une société par sélection. Les valeurs d'une commande ou d'un CRA en devise différente sont converties dans la devise société à la date retenue. La prévision d'échéances 90 jours ne représente pas un solde bancaire prévisionnel complet. Les marges CRA sont des marges directes, hors charges indirectes et régularisations non saisies.
- La refonte graphique couvre le cockpit, les styles globaux et les vues métier ciblées. Les composants des autres écrans, menus applicatifs natifs et formulaires d'administration Odoo sont conservés ; aucun client web Odoo parallèle.
