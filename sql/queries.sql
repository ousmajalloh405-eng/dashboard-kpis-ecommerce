-- Requêtes d'analyse. Elles redonnent les mêmes chiffres que les mesures DAX :
-- c'est un bon moyen de vérifier le dashboard.

-- name: kpis_globaux
SELECT
    SUM(montant)                                                   AS ca_net,
    SUM(montant) FILTER (WHERE type_ligne = 'Vente')               AS ca_brut,
    -SUM(montant) FILTER (WHERE type_ligne = 'Retour')
        / SUM(montant) FILTER (WHERE type_ligne = 'Vente')         AS taux_retour,
    COUNT(DISTINCT facture) FILTER (WHERE type_ligne = 'Vente')    AS commandes,
    SUM(montant) FILTER (WHERE type_ligne = 'Vente')
        / COUNT(DISTINCT facture) FILTER (WHERE type_ligne = 'Vente') AS panier_moyen,
    COUNT(DISTINCT client_id)
        FILTER (WHERE type_ligne = 'Vente' AND client_id <> 0)     AS clients_actifs
FROM fact_ventes;

-- name: ca_mensuel
-- LAG() lit la ligne précédente : ici, le mois d'avant.
-- Attention : décembre 2011 (9 jours) est comparé ici à novembre entier.
WITH mensuel AS (
    SELECT d.annee_mois_tri, d.annee_mois, SUM(f.montant) AS ca_net
    FROM fact_ventes f
    JOIN dim_date d USING (date)
    GROUP BY d.annee_mois_tri, d.annee_mois
)
SELECT
    annee_mois,
    ca_net,
    ca_net / LAG(ca_net) OVER (ORDER BY annee_mois_tri) - 1 AS evolution
FROM mensuel
ORDER BY annee_mois_tri;

-- name: evolution_n_1
-- Les 9 premiers jours de décembre 2011 face aux mêmes jours de 2010.
SELECT
    SUM(montant) FILTER (WHERE date >= '2011-12-01')                      AS ca_2011,
    SUM(montant) FILTER (WHERE date BETWEEN '2010-12-01' AND '2010-12-09') AS ca_2010,
    SUM(montant) FILTER (WHERE date >= '2011-12-01')
        / SUM(montant) FILTER (WHERE date BETWEEN '2010-12-01' AND '2010-12-09') - 1 AS evolution
FROM fact_ventes;

-- name: top_produits
SELECT p.produit, SUM(f.montant) AS ca_net, SUM(f.quantite) AS unites
FROM fact_ventes f
JOIN dim_produit p USING (produit_id)
GROUP BY p.produit
ORDER BY ca_net DESC
LIMIT 10;

-- name: ventes_par_pays
SELECT p.pays, SUM(f.montant) AS ca_net,
       SUM(f.montant) / SUM(SUM(f.montant)) OVER () AS part
FROM fact_ventes f
JOIN dim_pays p USING (pays_id)
GROUP BY p.pays
ORDER BY ca_net DESC;

-- name: segments_rfm
SELECT segment, COUNT(*) AS clients, SUM(montant_net) AS ca_net,
       SUM(montant_net) / SUM(SUM(montant_net)) OVER () AS part_ca
FROM dim_client
WHERE client_id <> 0
GROUP BY segment
ORDER BY ca_net DESC;

-- name: nouveaux_vs_recurrents
SELECT d.annee_mois,
       COUNT(DISTINCT f.client_id) FILTER (WHERE f.statut_client = 'Nouveau')   AS nouveaux,
       COUNT(DISTINCT f.client_id) FILTER (WHERE f.statut_client = 'Récurrent') AS recurrents
FROM fact_ventes f
JOIN dim_date d USING (date)
WHERE f.type_ligne = 'Vente'
GROUP BY d.annee_mois_tri, d.annee_mois
ORDER BY d.annee_mois_tri;

-- name: retention
-- Recalcule la rétention depuis les ventes, sans passer par agg_cohortes.
WITH activite AS (
    SELECT DISTINCT
        f.client_id,
        c.mois_cohorte,
        (EXTRACT(YEAR FROM AGE(DATE_TRUNC('month', f.date), c.mois_cohorte)) * 12
         + EXTRACT(MONTH FROM AGE(DATE_TRUNC('month', f.date), c.mois_cohorte)))::int AS mois_ecoules
    FROM fact_ventes f
    JOIN dim_client c USING (client_id)
    WHERE f.type_ligne = 'Vente' AND f.client_id <> 0 AND f.date < '2011-12-01'
)
SELECT
    (EXTRACT(YEAR FROM mois_cohorte) * 100 + EXTRACT(MONTH FROM mois_cohorte))::int AS cohorte_tri,
    mois_ecoules,
    COUNT(*) AS clients_actifs,
    COUNT(*)::numeric / FIRST_VALUE(COUNT(*)) OVER (
        PARTITION BY mois_cohorte ORDER BY mois_ecoules) AS retention
FROM activite
GROUP BY mois_cohorte, mois_ecoules
ORDER BY mois_cohorte, mois_ecoules;
