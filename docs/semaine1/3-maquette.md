# Livrable 3 — Maquette globale

## 3.1 Diagramme d'architecture

```mermaid
flowchart LR
    user["Utilisateur métier"]
    ui["Interface Streamlit"]
    api["API FastAPI"]
    subgraph lib["Bibliothèque Python demandpilot"]
        data["Traitement des données: chargement, validation, préparation"]
        fc["Moteur de prévision: modèles de base et lissage exponentiel"]
        ev["Moteur d'évaluation: MAE, RMSE, WAPE, validation chronologique"]
        ins["Analyses: variations de demande, risque de stock estimé"]
        ag["Assistant: fonctions-outils et réponses par modèles de phrases"]
    end
    ds[("Jeux de données CSV: échantillon synthétique ou extrait M5")]
    llm["Fournisseur LLM optionnel"]
    user --> ui
    ui -->|"requêtes HTTP JSON"| api
    api --> data
    api --> fc
    api --> ins
    api --> ag
    data --> ds
    fc --> ev
    ag --> fc
    ag --> ins
    ag -.->|"reformulation seulement"| llm
```

Le diagramme ne contient que des composants réellement présents dans le dépôt. Le stockage se limite à des **fichiers CSV** (SQLite n'est pas utilisé dans le MVP). Le fournisseur LLM est **optionnel et désactivé par défaut**.

## 3.2 Rôle de chaque composant

| Composant | Rôle | Emplacement |
|---|---|---|
| Utilisateur métier | Responsable d'approvisionnement ou de stock qui consulte, interroge et décide | — |
| Interface Streamlit | Affiche les pages, les graphiques et le chat ; ne fait aucun calcul ; appelle l'API | `frontend/` |
| API FastAPI | Valide les requêtes (Pydantic), appelle la bibliothèque, traduit les erreurs en messages lisibles | `src/demandpilot/api/` |
| Traitement des données | Charge le CSV, contrôle le schéma, construit les séries journalières, signale les valeurs manquantes | `src/demandpilot/data/` |
| Moteur de prévision | Valide la série, évalue les modèles candidats, sélectionne le meilleur, produit la prévision ; repli pour les produits récents | `src/demandpilot/forecasting/` |
| Moteur d'évaluation | Calcule MAE, RMSE, WAPE (MAPE partiel) ; découpage chronologique et validation glissante | `forecasting/evaluator.py` |
| Analyses | Statistiques descriptives, tendances, saisonnalité hebdomadaire, variations de demande, risque de stock **estimé** | `src/demandpilot/analytics/` |
| Assistant | Comprend la question, appelle les fonctions-outils, rédige la réponse à partir des chiffres calculés | `src/demandpilot/agent/` |
| Fournisseur LLM (optionnel) | Peut reformuler une réponse déjà calculée ; rejeté s'il introduit des chiffres nouveaux | `agent/llm.py` |
| Jeux de données CSV | Échantillon synthétique de développement ou extrait M5 converti ; inventaire facultatif | `data/` |

## 3.3 Flux de données

1. Au démarrage, l'API charge le fichier CSV configuré, le **valide** et le garde en mémoire (une seule fois).
2. Pour une requête, la couche de données construit la série journalière du magasin et du produit choisis ; les jours sans donnée restent « manquants ».
3. Le moteur de prévision interpole les manquants, **évalue chaque modèle** sur des fenêtres chronologiques (entraînement sur le passé, test sur les jours suivants), sélectionne le modèle, puis le réentraîne sur tout l'historique pour prédire l'horizon.
4. Le résultat (prévision, métriques, comparaison, avertissements) revient à l'API puis à Streamlit sous forme JSON.
5. L'assistant réutilise ces mêmes résultats via ses fonctions-outils ; il n'a pas d'autre source de chiffres.

```mermaid
sequenceDiagram
    actor U as Utilisateur
    participant S as Streamlit
    participant A as FastAPI
    participant D as Donnees CSV
    participant F as Moteur de prevision
    U->>S: Choisit magasin, produit et horizon
    S->>A: POST /forecasts
    A->>D: Lire la serie validee
    D-->>A: Serie journaliere
    A->>F: Demander la prevision
    F->>F: Evaluer les modeles puis selectionner
    F-->>A: Prevision, metriques, avertissements
    A-->>S: Reponse JSON
    S-->>U: Graphique et explication
```

## 3.4 Parcours utilisateur

```mermaid
flowchart TD
    start["Ouvrir l'application"] --> ov["Overview: indicateurs, historique, top produits, tendances"]
    ov --> fc["Forecasts: choisir magasin, produit, horizon"]
    fc --> chart["Lire le graphique, le modèle retenu et l'explication"]
    chart --> perf["Performance: MAE, RMSE, WAPE, réel contre prévu"]
    chart --> ai["AI Assistant: poser une question"]
    perf --> ai
    ai --> watch["Identifier les produits à surveiller"]
    watch --> decide["Décision d'achat prise par l'utilisateur, hors application"]
```

## 3.5 Écrans

Maquettes textuelles (les captures réelles seront ajoutées dans `docs/semaine1/img/` quand l'interface sera stabilisée).
Charte : fond blanc ou gris clair, texte bleu marine, accent bleu, cartes d'indicateurs, pas d'ornement superflu.

### Écran 1 — Overview

```text
+------------------------------------------------------------------------+
| Overview                                          [Barre latérale]     |
| Historical sales for the selected store            Magasin: [All v]    |
|                                                    Source: SYNTHETIC   |
| +--------------+ +--------------+ +-----------+ +-----------+          |
| | Total sales  | | Avg daily    | | Products  | | Stores    |          |
| | 50 929       | | 139,5        | | 7         | | 3         |          |
| +--------------+ +--------------+ +-----------+ +-----------+          |
| [ Min | Max | Jours à zéro | Jours manquants ]                         |
| +--------------------------------------------------------------------+ |
| |  Graphique: ventes quotidiennes + moyenne sur 7 jours              | |
| +--------------------------------------------------------------------+ |
| +----------------------------+ +-------------------------------------+ |
| | Top produits (barres)      | | Variation de la demande (barres)    | |
| +----------------------------+ +-------------------------------------+ |
| Tendances: en hausse | en baisse | historique insuffisant              |
+------------------------------------------------------------------------+
```

Les valeurs affichées proviennent de l'échantillon **synthétique** (tous magasins) ; elles illustrent la mise en page.

### Écran 2 — Forecasts

```text
+------------------------------------------------------------------------+
| Forecasts                       Barre latérale: Magasin, Produit,      |
|                                 Horizon (7–90 j)                       |
| [Demande attendue] [Par jour] [Modèle retenu] [WAPE de validation]     |
| (!) Avertissement: historique limité / séries interpolées              |
| +--------------------------------------------------------------------+ |
| | Historique (trait plein) + prévision (pointillés), début prévision | |
| +--------------------------------------------------------------------+ |
| Pas d'intervalle de prédiction: aucune méthode d'incertitude validée   |
| Explication: texte généré à partir des valeurs calculées               |
| Vue stock: couverture estimée (estimation, pas une probabilité)        |
| [Tableau de prévision]  [Télécharger CSV]                              |
+------------------------------------------------------------------------+
```

### Écran 3 — Performance

```text
+------------------------------------------------------------------------+
| Performance                      Barre latérale: Magasin, Produit,     |
|                                  Horizon de validation                 |
| [MAE] [RMSE] [WAPE]      (?) Que signifient ces métriques ?            |
| +--------------------------------------------------------------------+ |
| | Réel contre prédit sur les fenêtres de validation                  | |
| +--------------------------------------------------------------------+ |
| +--------------------------------+ +---------------------------------+ |
| | Comparaison des modèles (WAPE) | | Tableau: MAE, RMSE, WAPE, choisi | |
| +--------------------------------+ +---------------------------------+ |
| Analyse des erreurs: erreur par jour | erreur par jour de la semaine   |
+------------------------------------------------------------------------+
```

### Écran 4 — AI Assistant

```text
+------------------------------------------------------------------------+
| AI Assistant                     Barre latérale: Magasin, Produit      |
| Mode déterministe: réponses issues des calculs de l'application        |
| [Quel magasin ?] [À surveiller ?] [Hausse/baisse ?] [Précision ?]      |
| +--------------------------------------------------------------------+ |
| | Vous : Which products should we monitor?                           | |
| | Assistant : liste construite depuis get_inventory_risks            | |
| |   (v) Données utilisées: get_inventory_risks                       | |
| +--------------------------------------------------------------------+ |
| [ Posez votre question ...                                          ]  |
+------------------------------------------------------------------------+
```

## 3.6 Correspondance fonctionnalités ↔ écrans ↔ composants

| Fonctionnalité MVP | Écran(s) | Endpoints API | Modules principaux |
|---|---|---|---|
| **MVP-1** Analyse des ventes | Overview | `/sales/summary`, `/sales/history`, `/sales/top-products`, `/sales/products`, `/sales/stores` | `data/`, `analytics/sales_analysis.py`, `analytics/seasonality.py` |
| **MVP-2** Prévision et évaluation | Forecasts, Performance | `POST /forecasts`, `GET /forecasts/metrics` | `forecasting/` |
| **MVP-3** Assistant et alertes | AI Assistant (+ vue stock de Forecasts, tendances d'Overview) | `POST /agent/chat`, `/insights/demand-changes`, `/insights/inventory-risks` | `agent/`, `analytics/inventory.py` |
