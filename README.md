> **V5.1.1 – nouvelle livraison.** Pour installer la version métier TAM/SCS/ALID/OCP, suivre en priorité [GUIDE_INSTALLATION_RECETTE_V511.md](GUIDE_INSTALLATION_RECETTE_V511.md). Le guide ci-dessous couvre principalement le jeu fictif historique. Le port de cette livraison est 8072.

# KORV ERP V5.1 — Odoo 17 Community — candidate de recette

Version source complète consolidée à partir de KORV_ERP_V4_CORRIGE.zip. Les 18 modules précédents sont conservés ; l'extension `korv_business_v5` porte les évolutions principales. Le code est livré pour recette et non pour production. Aucune exécution Odoo/Docker n'a été possible dans l'environnement de construction : le contrôle statique PASS n'est pas une validation du registre Odoo, des vues, des assets, des droits ou des écritures comptables.

## Installation Mac sans toucher à la V4

Décompresser l'archive dans un nouveau dossier `KORV_ERP_V5_1_1_Odoo17`. Ne pas remplacer le dossier V4. Docker Desktop doit être lancé. Compose utilise le projet dédié `korv_erp_v511`, des volumes propres et le port local 8072 (V4 : 8069). Ne jamais exécuter `docker compose down -v` sur un environnement à conserver.

Depuis le nouveau dossier :

```bash
bash scripts/start.sh
```

Cette commande de création du .env est à faire UNE SEULE FOIS, avant le démarrage initial. Ne pas renouveler le mot de passe si le volume PostgreSQL existe. Conserver `.env` localement, jamais dans le ZIP.

Ouvrir http://127.0.0.1:8072/web/database/manager. Créer `korv_demo`, sélectionner français, Cameroun, sans données de démonstration natives. Choisir un mot de passe administrateur robuste et sécuriser le mot de passe maître Odoo. En cas d'erreur de démarrage : `docker compose logs --tail=100 odoo`.

```bash
bash scripts/install_recette.sh korv_demo
bash scripts/load_demo.sh
```

`install_recette.sh` attend une base Odoo créée via l'interface et installe `korv_erp`. `load_demo.sh` configure uniquement la base `korv_demo`, charge le jeu V2, les extensions V5 et V5.1 ainsi que sept profils de recette. Si les comptes/journaux sont partiellement configurés, il s'arrête pour éviter d'écraser la comptabilité. Initialiser le plan comptable Cameroun via Facturation > Configuration > Paramètres et la devise XAF avant de relancer. En cas d'erreur, conserver la sortie complète. Les scripts ne sont pas exécutés sur `korv_recette` ni sur la V4. Le jeu V2 avait fonctionné dans la V4 ; le chargement sous V5 et son extension n'ont pas été exécutés ici. Ne pas relancer manuellement un script V2 si son marqueur est déjà présent.

Se connecter sur http://127.0.0.1:8072/web?db=korv_demo ; choisir KORV Consulting Africa et les six derniers mois dans le cockpit. Le chargement configure les profils de test et demande un mot de passe local (12 caractères minimum). La V5.1 ajoute une caisse fictive, des achats et avances fictifs et des écritures comptables de démonstration ; ne jamais utiliser ces scripts sur des données de production. Les différentes étapes sont journalisées séparément, les étapes réussies sont conservées et ne sont pas rejouées.

## Tests et sauvegarde

```bash
python3 scripts/check_static.py
bash scripts/test_recette.sh
```

Le deuxième script crée une nouvelle base `korv_tests_v5_<horodatage>` et exécute les tests disponibles de Staffing, Pilotage et V5. Ne pas le confondre avec la recette manuelle du guide. Vérifier la fin du journal Odoo. Aucun résultat de ces tests d'intégration n'est inclus dans la livraison. Avant migration, sauvegarder V4 via gestionnaire de bases (ZIP avec filestore). Restaurer une **copie** dans la pile V5 distincte, sous le nom `korv_demo`, et seulement alors exécuter `bash scripts/upgrade_recette.sh --copie-restauree`. La migration sur copie n'est pas validée ; si la restauration par l'interface échoue, ne pas toucher à V4. Préférer l'installation neuve pour le premier essai.

## Documentation

- GUIDE_V5.md : parcours par rôle et configurations métier.
- RECETTE.md : scénarios existants et recette V5 à compléter.
- CHANGELOG.md : changements et limites.
- VALIDATION_STATIQUE.txt : résultat réel du contrôle statique.
- UTILISATION.md et docs/README_V4.md : documentation héritée ; les nouvelles consignes priment.

## Préparation du déploiement Docker

`Dockerfile` construit l'image Odoo 17 avec les modules de `custom_addons`. `compose.production.yaml` fournit une base de déploiement séparée de la recette locale : Odoo n'est pas publié directement, PostgreSQL reste sur le réseau Docker et Caddy gère le HTTPS pour `korv-consulting.fr`. Avant le démarrage, configurer le DNS du domaine vers le serveur, autoriser les ports 80/443, puis créer le fichier de secrets local :

```bash
cp .env.production.example .env.production
chmod 600 .env.production
```

Remplacer les deux secrets d'exemple par des valeurs longues et aléatoires, puis ajuster `ODOO_DB_FILTER` au nom exact de la base validée. Vérifier la configuration et démarrer avec :

```bash
docker compose --env-file .env.production -f compose.production.yaml config --quiet
docker compose --env-file .env.production -f compose.production.yaml up -d
```

La commande `config` ne démarre aucun service. Ne lancez `up -d` et ne pointez pas le DNS vers ce serveur qu'après avoir défini et testé une procédure de restauration complète (base **et** filestore) et validé les modules et paramètres métier. Cette pile ne comprend pas cette procédure. Ne pas utiliser les scripts de recette ou les fixtures. Cette livraison reste explicitement une candidate de recette, pas une version certifiée pour la production; cette configuration prépare l'hébergement mais ne vaut pas validation opérationnelle ou métier.

La V5 n'inclut ni Odoo Enterprise ni un nouveau moteur comptable. Le module de paie camerounaise hérité reste optionnel et non certifié. Aucun taux fiscal, barème légal HS ni compte bancaire réel n'est imposé. Le paquet Cameroun de démonstration peut inclure des taxes standard ne correspondant pas au régime réel de KORV. Valider tous les paramètres avec le comptable avant production.

## Recette V5.1

Voir `GUIDE_V51.md` pour les comptes de test, achats collectifs, renouvellements, CRA, trésorerie, preuves EPI et contrôles comptables. La tâche de renouvellement automatique est désactivée par défaut. Réactiver uniquement dans une recette maîtrisée.
