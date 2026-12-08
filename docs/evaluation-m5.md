# Évaluation multi-séries sur M5

## Protocole

Évaluation chronologique sur les 3 magasins de l'extrait local (`CA_1`, `CA_2`, `TX_1`), avec les 3 produits les plus vendus de chaque magasin : **9 séries produit-magasin**. Chaque méthode est évaluée sur trois fenêtres successives de 28 jours, entraînée uniquement sur les dates précédant la fenêtre vérifiée. Les chiffres ci-dessous sont les médianes entre séries, pour limiter l'effet des références à très gros volume.

Commande de reproduction depuis la racine du dépôt :

```powershell
python scripts/evaluate_m5.py --sales data/processed/sales_m5.csv --series-per-store 3
```

Cette commande produit un rapport agrégé dans `reports/forecast_backtest_summary.csv` et un détail par série local (non versionné, car le jeu de données M5 n'est pas inclus dans Git).

## Résultats observés

| Méthode | MAE médiane (unités/jour) | WAPE médian | RMSE médian | Séries où retenue |
|---|---:|---:|---:|---:|
| Moyenne saisonnière | 8,95 | 21,7 % | 11,15 | 7/9 |
| Lissage exponentiel | 9,02 | 22,6 % | 10,99 | 2/9 |
| Prévision saisonnière naïve | 10,36 | 28,4 % | 12,86 | 0/9 |
| Moyenne mobile | 10,62 | 31,2 % | 12,83 | 0/9 |
| Prévision naïve | 20,35 | 55,8 % | 23,12 | 0/9 |

Sur cet échantillon, la moyenne saisonnière est la meilleure médiane WAPE et la sélection existante la retient sur 7 séries. Cela ne prouve pas qu'elle soit la meilleure sur tous les produits : l'évaluation porte sur les 3 références les plus vendues de chacun des 3 magasins utilisés.

## Prix, promotions et événements

Les fichiers M5 normalisés contiennent le prix hebdomadaire, un indicateur de promotion estimé à partir du prix et les jours d'événement du calendrier. Dans la page **Prévisions**, les dates de promotion et d'événement et la variation de prix peuvent maintenant être simulées sur la prévision de base. La simulation du prix utilise la pente historique entre logarithmes de prix et ventes pour le produit et le magasin sélectionnés. Elle exige au moins 30 observations positives et trois prix distincts.

Cette pente est une association descriptive : prix, promotions, jour de semaine et autres facteurs peuvent se confondre. Les effets sont affichés comme scénarios et ne sont pas présentés comme un modèle causal ni comme des variables apprises par le modèle sélectionné. L'intégration de covariables futures dans l'entraînement et la validation reste un travail distinct ; les futures valeurs de prix et de promotion ne sont pas présentes dans l'extrait de ventes actuel.
