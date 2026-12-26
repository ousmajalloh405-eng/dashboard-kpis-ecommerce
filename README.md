# Dashboard KPIs E-commerce

Un pipeline Python qui nettoie 541 909 lignes de ventes réelles, les range dans une base PostgreSQL en étoile et alimente un dashboard Power BI de 4 pages.

![Aperçu des résultats](images/apercu.png)

*Aperçu généré en Python (`src/apercu.py`). Ce n'est pas une capture de Power BI.*

## Problème métier

Une boutique en ligne ne voit pas clairement ses performances : combien elle vend vraiment, à qui, et si ses clients reviennent. Excel ne suffit plus pour ce volume.

## Résultats

Période : du 1er décembre 2010 au 9 décembre 2011.

- **9,77 M£ de ventes nettes**, pour 19 773 commandes et un panier moyen de 518 £
- **La fin d'année porte l'activité** : novembre 2011 atteint 1,43 M£, contre 0,48 M£ en avril
- **Le Royaume-Uni représente 85 % des ventes**
- **24 % des clients (les « Champions ») génèrent 67 % du CA** des clients identifiés
- **756 clients « À risque »** ont rapporté 844 k£ et n'achètent plus récemment : c'est la première cible à relancer
- **65 % des clients** ont passé au moins deux commandes

## Architecture

```mermaid
flowchart LR
    A[CSV brut<br/>541 909 lignes] --> B[ETL Python<br/>pandas]
    B --> C[(PostgreSQL<br/>modèle en étoile)]
    B --> D[Fichiers CSV propres]
    D --> E[Power BI<br/>20 mesures DAX]
```

Le modèle contient les ventes (`fact_ventes`) et quatre dimensions : date, produit, client et pays.

## Installation

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env              # puis choisir un mot de passe
python -m src.etl_pipeline        # nettoie les données (téléchargées si absentes)
docker compose up -d              # lance PostgreSQL
python -m src.db_setup            # charge la base
python -m pytest                  # lance les tests
```

Le dashboard s'ouvre avec `dashboards/ecommerce.pbip` : voir le [guide Power BI](docs/GUIDE_POWER_BI.md).

## Règles de nettoyage

| Règle | Lignes retirées |
|---|---|
| Doublons exacts | 5 268 |
| Prix nul ou négatif (ajustements de stock, dettes) | 2 512 |
| Codes hors produits (port, frais bancaires, remises) | 2 921 |
| **Lignes conservées** | **531 208** |

Les annulations sont conservées avec un montant négatif. Les supprimer gonflerait le chiffre d'affaires de 476 k£.

## Limites

- **Conversion simulée.** Le jeu de données ne contient pas de visites du site. Elles sont inventées par le script pour montrer la méthode, sur une page à part et clairement signalée.
- **Comparaison N-1 limitée** aux 9 premiers jours de décembre (+9,8 %), seuls jours présents sur deux années.
- **15 % du CA net** vient d'achats sans code client. Il est compté dans les ventes, mais pas dans l'analyse des clients.
- **Première cohorte à lire avec prudence** : les clients de décembre 2010 ont pu acheter avant le début des données.
- **Actualisation quotidienne** : `scripts/run_daily.sh` est fourni, mais n'est pas déployé.
- **Rapport Power BI** : sa structure est validée avec les schémas de Microsoft, mais l'affichage et les mesures DAX restent à contrôler dans Power BI Desktop.

## Technologies

Python (pandas, SQLAlchemy), PostgreSQL, SQL, Power BI (DAX, Power Query), Docker, pytest

## Sources

- Données : [Online Retail, UCI](https://archive.ics.uci.edu/dataset/352/online+retail), copie CSV hébergée par Databricks
- Énoncé : projet 6 de [pimp-your-portfolio](https://github.com/gpenessot/pimp-your-portfolio), de Gaël Penessot

## Auteur

Ousmane Diallo : [LinkedIn](https://www.linkedin.com/in/ousmane-diallo-b8a2b83b9/) | [GitHub](https://github.com/ousmajalloh405-eng)
