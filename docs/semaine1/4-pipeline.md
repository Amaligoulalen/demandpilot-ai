# Livrable 4 — Pipeline de tâches

Projet **DemandPilot AI** — équipe de deux étudiantes sur 4 semaines.

| Membre | Compte GitHub |
|---|---|
| Amal Igoulalen | `Amaligoulalen` |
| Siham Bouharfe | `Siham-Bouharfe` |

## 4.1 Hypothèses de planification

- **Unité de charge** : 1 jour (j) = une journée de travail effectif d'environ 4 heures, étudiantes en parallèle d'autres cours. Aucune tâche ne dépasse 2 j.
- **Capacité** : 5 j par semaine et par personne, soit 20 j chacune sur 4 semaines. Les dates du Gantt sont **indicatives** (début le lundi 30/11/2026, week-ends exclus) et sont à décaler selon votre calendrier réel.
- **Point de départ** : le dépôt contient déjà un prototype fonctionnel (analyse, prévision, évaluation, API, interface, assistant, tests) produit avec l'aide d'un assistant IA. Les tâches ci-dessous sont donc des tâches de **prise en main, validation, adaptation, extension et évaluation sur données réelles** que vous devez réellement réaliser et comprendre. Déclarez l'usage d'outils d'IA conformément au règlement de votre établissement.
- Les attributions sont des **propositions** ; les issues GitHub sont à créer manuellement (voir `docs/github-workflow.md`).

## 4.2 Tableau des tâches

Fonctionnalités MVP : **MVP-1** Analyse des ventes ; **MVP-2** Prévision et évaluation ; **MVP-3** Assistant et alertes ; **Transverse** : organisation, documentation, qualité, déploiement.

| ID | Tâche | Responsable | Durée | Semaine | Dépend de | Critère de fin mesurable | Fonct. |
|---|---|---|---|---|---|---|---|
| T01 | Créer le dépôt GitHub, inviter la coéquipière, protéger main | Amal | 1 j | S1 | — | Dépôt accessible aux deux comptes ; push direct sur main refusé | Transverse |
| T02 | Compte Kaggle, règles acceptées, téléchargement M5, vérification des fichiers | Siham | 1 j | S1 | — | 3 fichiers M5 présents dans data/raw (hors Git) ; dimensions notées | MVP-1 |
| T03 | Prise en main : clone, setup_project.ps1, pytest | Siham | 1 j | S1 | T01 | pytest vert sur la machine de Siham ; API et Streamlit démarrent | Transverse |
| T04 | Rédiger 1-descriptif.md | Amal | 1 j | S1 | T01 | Sections 1.1 à 1.7 complètes, relues par Siham | Transverse |
| T05 | Premier script d'analyse (sales_analysis_demo.py) et notebook d'exploration | Siham | 1 j | S1 | T03 | Le script affiche résumé, comparaison de modèles et prévision sans erreur | MVP-1 |
| T06 | Revoir et compléter les modèles de base (naïf, moyenne mobile, saisonnier) | Amal | 1 j | S1 | T04 | Tests des 3 modèles verts ; séries trop courtes refusées proprement | MVP-2 |
| T07 | Rédiger 2-dataset.md et valider la structure de l'échantillon | Siham | 1 j | S1 | T02 | Chaque affirmation sur M5 vérifiée ou marquée « non vérifié » ; validate_sales_frame OK sur l'échantillon | MVP-1 |
| T08 | Rédiger 3-maquette.md (diagramme Mermaid, flux, écrans) | Amal | 1 j | S1 | T04 | Diagramme rendu sur GitHub ; 4 écrans décrits ; tableau fonctionnalité/écran | Transverse |
| T09 | Rédiger 4-pipeline.md (tâches, Gantt, chemin critique) | Amal | 1 j | S1 | T04 | Toutes les tâches ≤ 2 j avec responsable, dépendances, critère | Transverse |
| T10 | Évaluateur : MAE, RMSE, WAPE, validation chronologique, tests | Siham | 2 j | S1–S2 | T03 | WAPE = None si ventes totales nulles ; aucun découpage aléatoire ; tests verts | MVP-2 |
| T11 | Lissage exponentiel (Holt-Winters) et comparaison avec les modèles de base | Amal | 2 j | S2 | T06 | Modèle enregistré dans default_candidates ; ignoré (sans erreur) sur série courte | MVP-2 |
| T12 | API FastAPI : endpoints santé et ventes, schémas Pydantic | Siham | 1 j | S2 | T05 | /health et /sales/* répondent ; entrées invalides → erreur lisible sans trace | MVP-1 |
| T13 | Convertir un extrait M5 réel (prepare_m5.py) et valider le fichier normalisé | Siham | 2 j | S2 | T02, T07 | data/processed/sales_m5.csv chargé par load_sales ; /health indique « user-provided dataset » | MVP-1 |
| T14 | Service de prévision : sélection par validation et repli nouveaux produits | Amal | 2 j | S2 | T10, T11 | Modèle choisi sur le WAPE de validation ; produit < 28 jours → repli ou message clair | MVP-2 |
| T15 | API : POST /forecasts et GET /forecasts/metrics | Siham | 1 j | S2 | T12, T14 | Réponse avec prévision, modèle, métriques ; tests API verts | MVP-2 |
| T16 | Analyses : variations de demande et risque de stock estimé | Amal | 1 j | S2 | T06 | Hausse/baisse détectées ; risque « estimé » distinct de « confirmé » | MVP-3 |
| T17 | Assistant : fonctions-outils et réponses déterministes | Amal | 2 j | S3 | T14, T16 | Les outils renvoient des valeurs calculées ; identifiant inconnu refusé | MVP-3 |
| T18 | Streamlit : client API et page Overview | Siham | 2 j | S3 | T12 | KPI et graphiques affichés pour chaque magasin | MVP-1 |
| T19 | Streamlit : page Forecasts | Amal | 1 j | S3 | T15, T18 | Choix magasin/produit/horizon ; graphique historique + prévision | MVP-2 |
| T20 | Endpoint POST /agent/chat et page AI Assistant | Siham | 1 j | S3 | T17, T18 | Les 5 questions types obtiennent une réponse sans clé LLM | MVP-3 |
| T21 | Streamlit : page Performance | Siham | 1 j | S3 | T15, T18 | MAE/RMSE/WAPE, réel vs prédit, comparaison de modèles affichés | MVP-2 |
| T22 | Docker et docker-compose : « docker compose up » testé depuis un clone neuf | Amal | 1 j | S3 | T15, T18 | Frontend accessible sur :8501 via Compose | Transverse |
| T23 | Tests complémentaires : cas limites et données réelles | Siham | 1 j | S3 | T20 | Série courte, zéros, valeurs manquantes, nouveau produit : tous couverts | Transverse |
| T24 | Évaluation finale sur M5 réel et tableau de résultats (inclut la comparaison de modèles) | Amal | 2 j | S3–S4 | T13, T17 | Tableau des métriques par modèle et par série, commenté avec ses limites | MVP-2 |
| T25 | Démonstration MVP, revue de code croisée et correction des bugs | Siham | 2 j | S4 | T19, T20, T21, T22, T23 | Scénario de démo déroulé sans erreur ; aucun bug prioritaire ouvert | Transverse |
| T26 | Documentation finale : README, captures d'écran, architecture | Siham | 1 j | S4 | T19, T20, T21, T22 | Placeholders de captures remplacés ; commandes d'installation rejouées | Transverse |
| T27 | Déploiement (Docker sur une machine ou Streamlit Community Cloud) | Amal | 2 j | S4 | T22, T25 | URL de démonstration accessible ou procédure de déploiement reproductible | Transverse |
| T28 | Préparer la présentation finale | Siham | 1 j | S4 | T24, T26 | Diaporama avec démo, résultats, limites | Transverse |
| T29 | Répétition de la soutenance et démonstration | Amal | 1 j | S4 | T27, T28 | Démo déroulée dans le temps imparti | Transverse |

## 4.3 Jalons hebdomadaires

### Semaine 1 — Fondations et documentation

- [ ] Dépôt initialisé (T01, T03)
- [ ] Source du jeu de données choisie : M5 (T02, T07)
- [ ] Échantillon présent dans `data/sample/` et structure validée (T07)
- [ ] Description du projet, diagramme d'architecture, maquette et pipeline rédigés (T04, T08, T09)
- [ ] Premier script d'analyse des ventes fonctionnel (T05) ; modèles de base et évaluateur engagés (T06, T10)

### Semaine 2 — Moteur de prévision et API

- [ ] Modèles de prévision implémentés et comparés (T06, T11, T14)
- [ ] Évaluation des prévisions fonctionnelle : MAE, RMSE, WAPE, validation chronologique (T10)
- [ ] API opérationnelle (T12, T15)
- [ ] Traitement des données intégré, extrait M5 réel converti (T13) ; analyses de variation de demande (T16)

### Semaine 3 — Produit

- [ ] Interface Streamlit intégrée : 3 pages de données (T18, T19, T21)
- [ ] Assistant d'explication fonctionnel (T17, T20)
- [ ] Docker opérationnel (T22) ; tests complémentaires (T23)
- [ ] MVP démontrable de bout en bout ; évaluation finale sur M5 engagée (T24)

### Semaine 4 — Qualité et livraison

- [ ] Tests, évaluation finale, revue croisée et correction des bugs (T25, T24)
- [ ] Documentation finale (T26)
- [ ] Déploiement (T27)
- [ ] Présentation finale et répétition (T28, T29)

## 4.4 Diagramme de Gantt

Les tâches du chemin critique sont mises en évidence (`crit`). Dates indicatives.

```mermaid
gantt
    title DemandPilot AI - planning indicatif sur 4 semaines
    dateFormat YYYY-MM-DD
    axisFormat %d/%m
    excludes weekends
    section Amal
    T01 Depot GitHub et protection de main :crit, t01, 2026-11-30, 1d
    T04 Redaction 1-descriptif :crit, t04, 2026-12-01, 1d
    T06 Modeles de base :crit, t06, 2026-12-02, 1d
    T08 Redaction 3-maquette :t08, 2026-12-03, 1d
    T09 Redaction 4-pipeline :t09, 2026-12-04, 1d
    T11 Lissage exponentiel :crit, t11, 2026-12-07, 2d
    T14 Service de prevision et selection :crit, t14, 2026-12-09, 2d
    T16 Variations et risque de stock :t16, 2026-12-11, 1d
    T17 Assistant outils et reponses :crit, t17, 2026-12-14, 2d
    T19 Streamlit Forecasts :t19, 2026-12-16, 1d
    T22 Docker et Compose :t22, 2026-12-17, 1d
    T24 Evaluation finale M5 :t24, 2026-12-18, 2d
    T27 Deploiement :crit, t27, 2026-12-23, 2d
    T29 Repetition soutenance :crit, t29, 2026-12-25, 1d
    section Siham
    T02 Kaggle et telechargement M5 :t02, 2026-11-30, 1d
    T03 Prise en main environnement :t03, 2026-12-01, 1d
    T05 Premier script analyse :t05, 2026-12-02, 1d
    T07 Redaction 2-dataset :t07, 2026-12-03, 1d
    T10 Evaluateur MAE RMSE WAPE :t10, 2026-12-04, 2d
    T12 API sante et ventes :t12, 2026-12-08, 1d
    T13 Conversion M5 reel :t13, 2026-12-09, 2d
    T15 API forecasts et metrics :t15, 2026-12-11, 1d
    T18 Streamlit Overview :t18, 2026-12-14, 2d
    T20 Endpoint et page Assistant :crit, t20, 2026-12-16, 1d
    T21 Streamlit Performance :t21, 2026-12-17, 1d
    T23 Tests complementaires :crit, t23, 2026-12-18, 1d
    T25 Demo MVP revue et bugs :crit, t25, 2026-12-21, 2d
    T26 Documentation finale :t26, 2026-12-23, 1d
    T28 Presentation finale :t28, 2026-12-24, 1d
```

## 4.5 Chemin critique

Chaîne de dépendances la plus longue (**16 jours** de travail enchaînés, hors contraintes de ressources) :

**T01** → **T04** → **T06** → **T11** → **T14** → **T17** → **T20** → **T23** → **T25** → **T27** → **T29**

| Étape | Tâche | Durée |
|---|---|---|
| T01 | Créer le dépôt GitHub, inviter la coéquipière, protéger main | 1 j |
| T04 | Rédiger 1-descriptif.md | 1 j |
| T06 | Revoir et compléter les modèles de base (naïf, moyenne mobile, saisonnier) | 1 j |
| T11 | Lissage exponentiel (Holt-Winters) et comparaison avec les modèles de base | 2 j |
| T14 | Service de prévision : sélection par validation et repli nouveaux produits | 2 j |
| T17 | Assistant : fonctions-outils et réponses déterministes | 2 j |
| T20 | Endpoint POST /agent/chat et page AI Assistant | 1 j |
| T23 | Tests complémentaires : cas limites et données réelles | 1 j |
| T25 | Démonstration MVP, revue de code croisée et correction des bugs | 2 j |
| T27 | Déploiement (Docker sur une machine ou Streamlit Community Cloud) | 2 j |
| T29 | Répétition de la soutenance et démonstration | 1 j |

Marge : le planning complet tient en 20 jours ouvrés, soit exactement les 4 semaines. **Il n'y a pratiquement pas de marge** ; tout retard sur les tâches critiques (en particulier T11 et T14, qui conditionnent l'API, l'assistant et l'interface) décale la soutenance.

Plan de contingence, par ordre de sacrifice : (1) limiter l'évaluation finale à 5 séries réelles ; (2) déployer uniquement avec Docker Compose en local ; (3) réduire la page Performance à MAE/RMSE/WAPE et au graphique réel vs prédit ; (4) garder l'assistant déterministe sans LLM.

## 4.6 Estimation de la charge

Jours de travail planifiés par semaine (une tâche de 2 j à cheval sur deux semaines est répartie jour par jour) :

| Membre | S1 | S2 | S3 | S4 | Total | Taux d'occupation (sur 20 j) |
|---|---|---|---|---|---|---|
| Amal | 5 | 5 | 5 | 4 | **19 j** | 95% |
| Siham | 5 | 5 | 5 | 4 | **19 j** | 95% |

Total équipe : 38 j. Répartition par domaine : Amal porte surtout le moteur de prévision, l'assistant et le déploiement ; Siham porte les données, l'API, l'interface et la qualité. Les deux revoient le code de l'autre via les pull requests.

## 4.7 Couverture des fonctionnalités MVP

| Fonctionnalité | Tâches | Ce qui est démontrable |
|---|---|---|
| MVP-1 Analyse des ventes | T02, T07, T05, T13, T12, T18 | Résumé, historique, valeurs manquantes, tendance, top produits |
| MVP-2 Prévision et évaluation | T06, T11, T10, T14, T15, T19, T21, T24 | Prévision à horizon choisi, modèle sélectionné, MAE/RMSE/WAPE, réel vs prédit |
| MVP-3 Assistant et alertes | T16, T17, T20 | Questions en langage naturel, produits à surveiller, risque de stock *estimé* |
| Transverse | T01, T03, T04, T08, T09, T22, T23, T25, T26, T27, T28, T29 | Dépôt, CI, Docker, documentation, soutenance |
