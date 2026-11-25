# Livrable 1 — Description du projet

**Projet : DemandPilot AI** — agent d'aide à la prévision de la demande
**Équipe :** Amal Igoulalen (`Amaligoulalen`) et Siham Bouharfe (`Siham-Bouharfe`)

## 1.1 Contexte et problème

Les entreprises de distribution et de production décident de leurs achats, de leur production et de leurs niveaux de stock à partir de
l'historique des ventes, d'analyses manuelles sous Excel et, souvent, de l'intuition. Ces méthodes sont longues, difficiles à
reproduire et ne mesurent presque jamais la fiabilité des estimations. Elles conduisent à des **sur-stocks** (capital immobilisé,
péremption, gaspillage), à des **ruptures** (ventes perdues, clients insatisfaits) et à une planification peu fiable.

Le besoin est un outil qui analyse l'historique des ventes, propose une prévision de la demande par produit et par magasin,
indique **dans quelle mesure cette prévision est fiable**, et explique le résultat dans un langage compréhensible par un
responsable non spécialiste des données.

## 1.2 Objectif du projet en une phrase

Fournir une application qui prévoit la demande par produit et par magasin, évalue la qualité de ces prévisions et les explique en langage métier à partir de résultats réellement calculés.

## 1.3 Utilisateurs cibles et scénario d'usage principal

**Utilisateurs cibles :** responsables d'approvisionnement ou de stock, planificateurs de production, responsables de magasin ou de
rayon, analystes commerciaux d'une PME ou d'une enseigne de distribution.

**Scénario principal :**

1. La responsable d'approvisionnement ouvre l'application et consulte la vue d'ensemble : ventes totales, moyenne journalière, produits les plus vendus, tendances.
2. Elle choisit un magasin et un produit, puis un horizon de prévision (par exemple 28 jours).
3. L'application affiche l'historique et la prévision sur un même graphique, le modèle retenu et la raison de ce choix.
4. Elle consulte la page de performance : erreurs MAE, RMSE et WAPE, comparaison des modèles, écart entre ventes réelles et prévues sur des périodes passées.
5. Elle demande à l'assistant : « Quels produits dois-je surveiller ? » ou « Explique la prévision pour ce produit ». Les réponses s'appuient sur les valeurs calculées par l'application.
6. Elle prend elle-même sa décision d'achat : l'application **aide à décider, elle ne passe aucune commande**.

## 1.4 Fonctionnalités du MVP

Le MVP officiel comporte trois fonctionnalités, toutes démontrables en soutenance et réalisables en quatre semaines par deux personnes.

| N° | Fonctionnalité | Ce que l'utilisateur peut faire | Critère de réussite démontrable |
|---|---|---|---|
| **MVP-1** | **Analyse des ventes historiques** | Sélectionner un magasin et un produit ; voir l'historique, le total, la moyenne journalière, le minimum et le maximum, les valeurs manquantes et la tendance | Les indicateurs affichés correspondent à un calcul indépendant sur le fichier de données ; les jours sans donnée sont signalés et non comptés comme des zéros |
| **MVP-2** | **Prévision de la demande et évaluation** | Choisir un horizon ; obtenir la prévision et le modèle sélectionné ; consulter MAE, RMSE, WAPE, la comparaison des modèles et le graphique réel contre prévu | Au moins quatre méthodes comparées (naïf, moyenne mobile, saisonnier naïf, lissage exponentiel) sur découpage chronologique ; aucune valeur future utilisée ; séries courtes gérées sans plantage |
| **MVP-3** | **Assistant et alertes de stock** | Poser des questions (pourquoi la demande augmente, quels produits surveiller, précision de la dernière prévision, magasin le plus demandé) ; voir les produits en hausse, en baisse ou à surveiller | Chaque réponse cite des valeurs issues de fonctions de calcul de l'application ; un identifiant inconnu est refusé ; fonctionne sans clé d'API externe |

Précisions de périmètre sur MVP-3 : le risque de stock est une **estimation** fondée sur la demande récente et, si elle est fournie, une photographie du stock actuel. Elle est distinguée d'une rupture **confirmée** (stock déclaré à zéro). L'application ne calcule **pas** de probabilité de rupture.

## 1.5 Composants techniques

| Composant | Choix | Rôle et état |
|---|---|---|
| **Modèle** | Prévision statistique : méthode naïve, moyenne mobile, saisonnier naïf, moyenne saisonnière, lissage exponentiel de Holt-Winters (statsmodels). Sélection par validation chronologique glissante sur le WAPE, avec préférence au modèle le plus simple à performance équivalente | Pas de réseau de neurones : une base fiable et mesurable avant toute sophistication. Le service permet d'ajouter d'autres modèles |
| **Stockage des données** | Fichiers CSV : échantillon `data/sample/` (**synthétique**) puis extrait M5 converti dans `data/processed/` ; données brutes hors Git | SQLite n'est pas utilisé dans le MVP (aucun besoin de persistance) ; il pourra être ajouté pour l'historique des prévisions si le temps le permet |
| **Outils** | Python 3.11, pandas, NumPy, statsmodels, Pydantic, Plotly, pytest | Traitement, modélisation, validation des entrées, graphiques, tests automatisés |
| **API** | FastAPI : `/health`, `/sales/*`, `/forecasts`, `/forecasts/metrics`, `/insights/*`, `/agent/chat` | Expose les calculs de la bibliothèque ; aucune logique de calcul dans les routes ; erreurs lisibles sans trace interne |
| **Interface** | Streamlit, quatre pages : Overview, Forecasts, Performance, AI Assistant | Communique avec l'API par HTTP uniquement |
| **Conteneurisation** | Docker et Docker Compose (service API et service interface) | Démarrage en une commande ; à vérifier sur nos machines (tâche T22) |
| **CI** | GitHub Actions : exécution de `pytest` à chaque push et pull request | Vérification automatique avant fusion sur `main` |
| **Assistant** | Fonctions-outils + réponses à partir de modèles de phrases ; module LLM optionnel, isolé, désactivé par défaut | Fonctionne sans clé d'API ; l'éventuel LLM ne peut que reformuler, et sa réponse est rejetée si elle contient un nombre non calculé |

## 1.6 Hors périmètre

- Passer des commandes d'achat ou de production, ou tout déclencher automatiquement : l'outil est une aide à la décision.
- Calcul d'une probabilité de rupture de stock ou d'intervalles de prédiction (aucune méthode d'incertitude validée n'est implémentée).
- Modèles de deep learning, prévision hiérarchique réconciliée, optimisation des quantités de commande.
- Utilisation, dans les modèles, des promotions, prix ou événements **futurs** (ils ne sont montrés qu'à titre descriptif sur l'historique).
- Gestion des utilisateurs, authentification, mise à l'échelle sur des millions de séries, orchestrateurs (Kubernetes, Kafka, Celery) et bases multiples.
- Intégration avec un ERP ou un système de caisse réel.
- Garantie de performance sur de vraies données de production : les mesures seront faites sur un extrait du jeu M5.

## 1.7 Différence avec le catalogue de projets d'origine

> **À compléter par l'équipe.** La fiche du catalogue d'origine ne figure pas dans le dépôt et n'a pas pu être consultée lors de la rédaction : nous ne pouvons donc pas décrire fidèlement ses exigences. Comparez cette section avec la fiche officielle avant la remise.

Écarts de périmètre **que nous avons choisis** et que nous pouvons déjà énoncer :

| Point | Idée générale d'un « agent de prévision » | Choix de notre projet |
|---|---|---|
| Autonomie | Un agent pourrait agir seul | L'application aide à décider ; elle n'exécute aucune commande |
| Assistant | Un LLM peut répondre librement | Les réponses viennent de fonctions de calcul ; le LLM est facultatif et ne peut pas inventer de chiffres |
| Modèles | Souvent un modèle complexe en vedette | Base simple d'abord, sélection sur performance mesurée, modèles complexes optionnels |
| Données | Données propriétaires d'entreprise | Jeu public M5 (accès Kaggle) avec **échantillon synthétique de secours**, clairement étiqueté |
| Périmètre | Plateforme complète | MVP de trois fonctionnalités tenant en quatre semaines pour deux personnes |
