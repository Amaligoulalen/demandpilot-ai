# Suivi des améliorations DemandPilot AI

## Changements réalisés

La page **Prévisions** présente une explication pédagogique du volume prévu, du modèle sélectionné et du WAPE de validation. Elle indique aussi les profils par jour de semaine et les effets calendaires constatés dans l'historique.

Les utilisateurs peuvent sélectionner des dates de promotions et de jours fériés/événements planifiés. Pour chaque type, l'application applique à ces dates l'écart moyen historique par rapport aux jours ordinaires. Si les deux effets sont sélectionnés pour la même date, leurs multiplicateurs se combinent. Le graphique, le total prévu et le CSV affichent le scénario ajusté ; le WAPE et l'explication de l'assistant restent ceux de la prévision de base.

Le graphique ajoute une plage indicative construite avec le 80e percentile des erreurs absolues des fenêtres de validation chronologique. Cette plage résume des erreurs passées. Ce n'est pas un intervalle prédictif calibré et aucune couverture future n'est garantie.

La vérification de stock sur la page de prévision compare également la demande du scénario sélectionné au stock actuel fourni. Elle affiche le manque potentiel et une date d'épuisement approximative. Le calcul ne tient pas compte des réapprovisionnements, du délai fournisseur ni d'un stock de sécurité.

L'interface est maintenant présentée en français, avec des raccourcis depuis l'accueil, des boutons plus lisibles et davantage d'espace au-dessus des titres pour éviter qu'ils passent sous la barre Streamlit. Les suggestions de l'assistant sont plus courtes et ses réponses déterministes suivent la langue de la question, y compris en français. Les détails techniques des outils sont masqués par défaut.

## Correspondance avec le besoin initial

| Besoin | État après ces changements |
|---|---|
| Analyser les ventes et les tendances | Implémenté sur l'échantillon ; à valider sur des données métier |
| Représenter la saisonnalité | Modèles hebdomadaires existants et profil des jours de semaine |
| Tenir compte des promotions et événements planifiés | Scénario interactif basé sur les effets moyens historiques ; pas encore intégré au modèle de prévision |
| Prévoir par produit et site | Implémenté |
| Mesurer l'erreur et s'ajuster | Comparaison par validation chronologique et sélection du meilleur candidat à chaque calcul ; pas de recalibrage continu en production |
| Expliquer les variations | Explication déterministe, tendances et effets calendaires historiques |
| Météo, économie, ERP | Non intégrés ; ces sources et leurs données futures ne sont pas présentes dans le dépôt |
| Incertitude | Plage empirique indicative depuis le backtest ; pas d'intervalle prédictif validé |
| Nouveaux produits | Repli sur des produits comparables lorsque les données le permettent |

## Essayer l'amélioration dans l'interface

1. Démarrer l'API et Streamlit (instructions dans le README), puis ouvrir `http://localhost:8501`.
2. Ouvrir **Prévisions** dans le menu Streamlit.
3. Sélectionner un magasin, un produit et l'horizon.
4. Choisir au besoin des dates dans les champs de promotion et de jours fériés/événements.
5. Lire l'encadré de scénario, la plage d'erreur indicative et la vérification de stock sous le graphique.

Avec les données synthétiques fournies, les dates proposées sont des scénarios d'exemple, pas un calendrier réel.

## Travaux qui nécessitent des ressources externes

- Le jeu M5 réel n'est pas versionné. Il faut obtenir les fichiers M5 et les placer dans `data/raw/` avant de lancer `scripts/prepare_m5.py`, puis mesurer les métriques sur plusieurs séries.
- La météo, les indicateurs économiques, un calendrier promotionnel opérationnel et les données ERP doivent être fournis par une source de données ou une API. Ils ne peuvent pas être validés avec le seul échantillon synthétique.
- Le lancement Docker doit être vérifié avec Docker Desktop installé. Un déploiement public nécessite aussi un hébergeur et des identifiants auxquels le dépôt n'a pas accès.
- Les tests automatisés et la validation visuelle de l'interface restent à exécuter dans l'environnement de développement avant de présenter ces changements comme validés.
