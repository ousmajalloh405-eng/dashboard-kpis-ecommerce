# Guide Power BI

## 1. Ouvrir le dashboard

1. Récupère le projet, puis lance `python -m src.etl_pipeline` pour créer les fichiers CSV.
2. Ouvre `dashboards\ecommerce.pbip` avec Power BI Desktop (version récente).
3. Clique sur **Accueil > Actualiser**. Power BI charge les fichiers CSV : les visuels sont vides avant cette étape.

**Le projet n'est pas dans `C:\06-dashboard-kpis-ecommerce` ?** Va dans **Transformer les données > Modifier les paramètres** et corrige `DossierDonnees`. Il doit pointer vers le dossier `data\powerbi`, sans `\` à la fin.

**Pourquoi un `.pbip` et pas un `.pbix` ?** Le `.pbip` contient le même rapport, mais en fichiers texte. GitHub peut donc montrer chaque modification. Pour obtenir un `.pbix` : **Fichier > Enregistrer sous**.

## 2. Vérifier les chiffres

Sans aucun filtre, tu dois trouver exactement :

| Indicateur | Valeur attendue |
|---|---|
| CA net | £9,771,318 |
| Commandes | 19 773 |
| Panier moyen | £518 |
| Clients actifs | 4 334 |
| Taux de retour | 4,6 % |
| Taux de réachat | 65,3 % |

Choisis ensuite « Nov 2011 » dans le filtre Mois : le CA net doit être de £1,427,125.

## 3. Les mesures à savoir expliquer

Toutes les formules sont dans `dashboards/mesures.dax`. Commence par ces quatre-là.

**CA net** : `SUM ( fact_ventes[montant] )`
Les retours sont négatifs, donc la somme les déduit toute seule. C'est comme une caisse : on compte ce qui reste après les remboursements.

**Panier moyen** : `DIVIDE ( [CA brut], [Commandes] )`
On divise les totaux. Faire la moyenne des lignes donnerait le prix moyen d'une ligne, pas celui d'une commande.

**Évolution mensuelle**
Décembre 2011 ne compte que 9 jours. La mesure le compare aux 9 premiers jours de novembre, pas au mois entier. Sinon on annoncerait une chute de 69 % qui n'existe pas.

**Rétention** : `DIVIDE ( clients actifs, taille de la cohorte )`
Sur 100 clients arrivés en janvier, combien achètent encore 3 mois plus tard ? C'est la question d'un gérant de salle de sport qui suit ses abonnés.

## 4. Les segments de clients (RFM)

Chaque client reçoit une note de 1 à 5 pour la **récence** (dernier achat) et la **fréquence** (nombre de commandes).

| Segment | Récence | Fréquence | Action possible |
|---|---|---|---|
| Champions | 4-5 | 4-5 | Les remercier, avant-premières |
| Fidèles | 3 et plus | 3 et plus | Programme de fidélité |
| Récents | 4-5 | 1-2 | Encourager le 2e achat |
| À risque | 1-2 | 3 et plus | Les relancer en priorité |
| À relancer | 3 | 1-2 | Offre limitée dans le temps |
| Perdus | 1-2 | 1-2 | Peu d'effort |

Le montant est aussi noté, mais il ne sert pas à choisir le segment.

## 5. Brancher Power BI sur PostgreSQL (facultatif)

Le dashboard lit les fichiers CSV pour s'ouvrir sans installer de base. Pour lire PostgreSQL, ouvre **Transformer les données**, choisis une table, puis **Éditeur avancé**, et colle par exemple :

```
let
    Source = PostgreSQL.Database("localhost:5434", "ecommerce"),
    Table = Source{[Schema = "public", Item = "fact_ventes"]}[Data]
in
    Table
```

Répète pour chaque table en changeant `Item`.

## 6. Questions d'entretien

1. Pourquoi un modèle en étoile plutôt qu'une seule grande table ?
2. Pourquoi garder les retours au lieu de les supprimer ?
3. Pourquoi décembre 2011 est-il exclu des cohortes ?
4. Que vaut le taux de conversion de ce dashboard ? (Réponse honnête : rien, il est simulé.)
