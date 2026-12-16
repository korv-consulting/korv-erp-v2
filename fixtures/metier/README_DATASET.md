# Jeu de recette métier KORV — TAM, SCS, ALID INDUSTRIES, OCP

À utiliser **uniquement avec KORV ERP V5.1.1**, dans une base neuve `korv_recette_metier`. Ce dossier contient les valeurs sources et les paramètres de simulation (`comptes.json`). Les scripts associés sont dans `scripts/` à la racine du projet. Ce n'est pas un dump de production ni un fichier de comptabilité officielle. Le ZIP complet du projet contient déjà ce jeu.

## Origine et distinctions

- TAM : effectifs 25/26/27 communiqués; facture `Facture_KORV-TAM-0004_MAD_2026-11.docx` (référence interne 0003, total imprimé différent de la somme des lignes); classeur `Preparation_Paie_Tractafric_Novembre_2026_27_MAD_CORRIGE.xlsx`, onglet Paie Novembre, 27 lignes réordonnées et anonymisées. La somme des présences est 551 jours, des absences 3 jours, des HS 237 h. Les dates, horaires, taux et tarifs par jour sont simulés. Le net cible global de 5 464 039,59 FCFA sert seulement de comparaison et n'est pas importé dans la paie.
- SCS / ALID : `Facture_Acompte_KORV_SCS_Option_2_Corrigee.pdf` désigne ALID INDUSTRIES, 2 875 000 FCFA prévisionnels, 700 000 d'acompte, 2 175 000 de solde. Relation SCS/ALID à confirmer, aucun encaissement confirmé. Les deux comptes sont distincts.
- OCP : besoin chauffeur/officier de transport, salaire net envisagé 200 000 FCFA, et pistes cantine, consommables/entretien, événements. Pas de prix de vente, facture, paiement ni contrat inventés.
- Caisse, avances, achats, reçus, mandats détaillés, candidats, objectifs, taux, prix et notes de frais : scénarios fictifs. L'assurance simulée de 15 300 FCFA par MAD est une répartition égale de la ligne documentaire 413 100 FCFA, pas une preuve de tarif réel.

Ne pas diffuser ce dossier hors de l'équipe de recette. Les données sources détaillées concernant les personnes ne sont pas incluses (ni nom, ni CNPS, ni salaire individuel, ni table de correspondance). Les coordonnées bancaires sont fictives. Les documents générés ne doivent pas être envoyés aux clients ou aux fournisseurs.

## Exécution

Créer et installer la base selon `GUIDE_INSTALLATION_RECETTE_V511.md`, puis à la racine du projet :

```bash
python3 scripts/check_fixture.py
bash scripts/load_recette_metier.sh
bash scripts/verify_recette_metier.sh
```

La vérification initiale est en lecture seule et peut signaler des écarts normaux après des manipulations de recette. Les scripts ne sont pas testés en exécution sur un serveur Odoo dans l'environnement de construction. Consulter le guide pour les valeurs attendues, commandes et scénarios R01–R24.
