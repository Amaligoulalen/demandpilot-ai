# Livrable 2 — Jeu de données

> **Statut au moment de la rédaction.** Le jeu de données réel **M5 n'a pas été téléchargé** : son téléchargement exige un compte Kaggle
> authentifié. Les informations ci-dessous proviennent de **documents tiers** (articles techniques, documentation de bibliothèques,
> page de miroir) consultés lors de la préparation ; elles doivent être **revérifiées sur les fichiers eux-mêmes** (tâches T02 et T13).
> Le fichier `data/sample/sales_sample.csv` du dépôt est un échantillon **SYNTHÉTIQUE**, pas un extrait de M5.

## 2.1 Nom et source

| Élément | Valeur |
|---|---|
| Nom | **M5 Forecasting – Accuracy** |
| Page des données | <https://www.kaggle.com/competitions/m5-forecasting-accuracy/data> |
| Nature | Ventes unitaires quotidiennes de produits de grande distribution aux États-Unis, avec calendrier et prix |

## 2.2 Propriétaire d'origine

Les données de ventes ont été fournies par **Walmart**. La compétition M5 a été organisée par le **Makridakis Open Forecasting Center (MOFC)**
de l'Université de Nicosie et hébergée sur Kaggle (sources tierces concordantes ; à reconfirmer sur la page officielle).

## 2.3 Méthode de téléchargement

1. Créer un compte Kaggle gratuit et **accepter les règles de la compétition** sur la page ci-dessus (nécessaire pour télécharger).
2. Générer un jeton d'API Kaggle, installer l'interface (`pip install kaggle`), puis :
   `kaggle competitions download -c m5-forecasting-accuracy -p data/raw`
3. Décompresser dans `data/raw/` (dossier ignoré par Git : **on ne versionne jamais les données brutes**).
4. Convertir un extrait avec `python scripts/prepare_m5.py ...` (voir `data/README.md`).

Voie alternative **non vérifiée** sans compte Kaggle : un enregistrement Zenodo tiers (DOI 10.5281/zenodo.12636070) présente une archive de 48,0 Mo
« M5 Forecasting Accuracy dataset ». Nous ne l'avons pas téléchargé et n'avons pas confirmé qu'il est identique aux fichiers Kaggle.

## 2.4 Volume

Chiffres rapportés par des sources tierces (**à vérifier après téléchargement**) :

| Mesure | Valeur rapportée |
|---|---|
| Produits | 3 049 |
| Catégories / départements | 3 (HOBBIES, FOODS, HOUSEHOLD) / 7 |
| Magasins | 10, répartis dans 3 États (CA, TX, WI) |
| Séries (produit × magasin) | 30 490 |
| Jours dans `sales_train_evaluation.csv` | 1 941 (colonnes `d_1` à `d_1941`) |
| Taille de `sales_train_evaluation.csv` | environ 115 à 120 Mo |

Nous n'utiliserons qu'**un extrait** (par exemple 3 magasins, 30 produits, 730 jours), converti au format normalisé du projet.

## 2.5 Structure

Fichiers nécessaires :

| Fichier | Contenu |
|---|---|
| `sales_train_evaluation.csv` (ou `sales_train_validation.csv`) | Format « large » : une ligne par série, une colonne par jour (`d_1`, `d_2`, …) |
| `calendar.csv` | Correspondance `d_N` ↔ date, semaine, jour de la semaine, événements |
| `sell_prices.csv` | Prix de vente par magasin, produit et semaine |

(`sample_submission.csv` n'est pas utilisé.)

## 2.6 Colonnes principales

Colonnes d'identification de `sales_train_*` : `id`, `item_id`, `dept_id`, `cat_id`, `store_id`, `state_id`. Colonnes de `calendar.csv` utilisées :
`d`, `date`, `wm_yr_wk`, `weekday`, `event_name_1`. Colonnes de `sell_prices.csv` : `store_id`, `item_id`, `wm_yr_wk`, `sell_price`.

**Structure normalisée utilisée par l'application** (une ligne par date × magasin × produit) :

| Colonne | Origine M5 | Remarque |
|---|---|---|
| `date` | `calendar.date` via `d` | |
| `store_id` | `store_id` | ex. `CA_1` |
| `product_id` | `item_id` | ex. `FOODS_1_001` |
| `category_id` | `cat_id` | colonne facultative, sert au repli « nouveau produit » |
| `sales` | colonne `d_N` | ventes unitaires |
| `price` | `sell_price` | |
| `promotion` | **dérivée** | M5 n'a pas d'indicateur de promotion ; **proxy** : prix < 95 % du prix médian du produit dans le magasin |
| `holiday` | `event_name_1` non vide | 1 si le calendrier signale un événement ce jour-là |
| `weekday` | `calendar.weekday` | |

## 2.7 Période couverte

Les colonnes `d_1` à `d_1941` couvrent 1 941 jours consécutifs (rapporté par des sources tierces). **Les dates exactes ne sont pas vérifiées ici** : elles seront lues
dans `calendar.csv` après téléchargement (tâche T02). L'échantillon synthétique couvre du 01/01/2025 au 31/12/2025 ; ces dates sont fictives.

## 2.8 Licence et conditions d'utilisation

**Non vérifiées.** Les conditions officielles figurent dans le règlement de la compétition sur Kaggle (connexion requise). Un enregistrement Zenodo tiers indique
« CC-BY 4.0 », mais nous ne nous appuyons pas sur cette mention. Engagements de l'équipe : lire le règlement avant usage, ne **pas** publier les fichiers bruts sur GitHub,
citer la source (compétition M5, MOFC – Université de Nicosie, données Walmart) dans le rapport et la présentation.

## 2.9 Données personnelles

Aucune donnée personnelle n'est attendue : les ventes sont agrégées par produit, magasin et jour, sans information sur les clients (à confirmer à la lecture de la description officielle).
L'échantillon synthétique ne contient évidemment aucune donnée personnelle.

## 2.10 Qualité des données

Points connus ou attendus, à vérifier sur les fichiers :

- **Demande intermittente** : beaucoup de jours à zéro pour les produits à faible rotation ; un zéro peut signifier « pas de vente » ou « produit indisponible » (indiscernable dans les données). Pour cette raison, la métrique WAPE est préférée au MAPE, et le MAPE n'est calculé que sur les jours de vente non nuls.
- **Prix manquants** pour les semaines où un produit n'était pas en vente : les modèles retenus n'utilisent pas le prix, qui n'est qu'informatif.
- **Pas d'inventaire** dans M5 : les alertes de stock restent « non évaluables » sans fichier de stock fourni par nos soins.
- **Pas d'indicateur de promotion** natif (proxy documenté ci-dessus).
- Règles de validation du projet : colonnes obligatoires, dates analysables, ventes numériques et positives, absence de doublons (date, magasin, produit) ; les valeurs manquantes sont signalées puis interpolées linéairement, jamais remplacées silencieusement par zéro.

## 2.11 Apport du jeu de données à chaque fonctionnalité MVP

| Fonctionnalité | Données utilisées |
|---|---|
| **MVP-1** Analyse des ventes | `date`, `store_id`, `product_id`, `sales` : totaux, moyenne, min/max, valeurs manquantes, tendance ; `weekday`, `promotion`, `holiday` pour les profils et effets descriptifs |
| **MVP-2** Prévision et évaluation | Série journalière `sales` par produit et magasin : modèles de base et lissage exponentiel ; découpage chronologique ; `category_id` pour le repli des produits récents |
| **MVP-3** Assistant et alertes | Résultats calculés par MVP-1 et MVP-2 ; `inventory_sample.csv` (**synthétique**, facultatif) pour estimer la couverture de stock |

## 2.12 Jeu de données alternatif et stratégie de repli

Stratégie en trois niveaux, du plus réaliste au plus dégradé :

1. **Extrait M5 réel** converti dans `data/processed/` (cible de la soutenance).
2. **Si l'accès Kaggle pose problème** : voie Zenodo décrite en 2.3 (à vérifier), ou sous-ensemble publié par un paquet tiers (le paquet R `m5` fournit un sous-ensemble nommé `tiny_m5`, source tierce non évaluée ici).
3. **Échantillon synthétique de secours** `data/sample/sales_sample.csv`, généré par `scripts/generate_synthetic_sample.py` (graine fixe, reproductible) : 3 magasins, 6 produits sur 365 jours, plus un produit lancé 12 jours avant la fin, avec jours à zéro, promotions, jours fériés et bruit. **Il est étiqueté « synthetic development sample » dans l'API (`/health`) et dans l'interface** ; les résultats obtenus dessus ne démontrent rien sur la performance réelle.

Autres jeux publics à étudier si M5 était inutilisable (**non vérifiés lors de la rédaction**) : « Store Item Demand Forecasting Challenge » et « Corporación Favorita Grocery Sales Forecasting » (Kaggle).

Basculer d'un jeu à l'autre ne demande **aucun changement de code** : il suffit de renseigner `DEMANDPILOT_SALES_PATH` dans `.env`.

## 2.13 Stratégie de test

- **Tests automatiques** (`pytest`, hors ligne, déterministes) : chargement, colonnes manquantes, ventes négatives ou non numériques, dates invalides, doublons, valeurs manquantes, agrégation des ventes ; conversion M5 testée sur un mini-fichier fabriqué au format M5.
- **Validation chronologique** : jamais de découpage aléatoire ; fenêtres glissantes où chaque modèle n'est entraîné que sur le passé.
- **Contrôle croisé du MVP-1** : les indicateurs de l'application sont comparés à un calcul pandas indépendant sur 3 séries choisies.
- **Cas limites** : série trop courte, série entièrement nulle (WAPE non défini), produit nouveau sans historique, horizon invalide.
- **Test sur données réelles** : après conversion de M5, exécution de `scripts/sales_analysis_demo.py` et comparaison de la précision des modèles sur au moins 10 séries (tâche T24).
- **Honnêteté des résultats** : les performances mesurées sur l'échantillon synthétique ne sont jamais présentées comme des résultats réels.
