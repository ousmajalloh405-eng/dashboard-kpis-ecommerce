-- Modèle en étoile : une table de faits (les ventes) entourée de ses dimensions.
DROP TABLE IF EXISTS fact_ventes, fact_sessions_simulees, agg_cohortes, qualite_etl,
                     dim_date, dim_produit, dim_pays, dim_client CASCADE;

CREATE TABLE dim_date (
    date            DATE PRIMARY KEY,
    annee           SMALLINT NOT NULL,
    trimestre       CHAR(2)  NOT NULL,
    mois_num        SMALLINT NOT NULL,
    mois            TEXT     NOT NULL,
    annee_mois      TEXT     NOT NULL,
    annee_mois_tri  INTEGER  NOT NULL,
    jour_num        SMALLINT NOT NULL,
    jour            TEXT     NOT NULL
);

CREATE TABLE dim_produit (
    produit_id    INTEGER PRIMARY KEY,
    code_produit  TEXT NOT NULL UNIQUE,
    produit       TEXT NOT NULL
);

CREATE TABLE dim_pays (
    pays_id  INTEGER PRIMARY KEY,
    pays     TEXT NOT NULL UNIQUE
);

CREATE TABLE dim_client (
    client_id          INTEGER PRIMARY KEY,   -- 0 = client anonyme
    code_client        TEXT NOT NULL UNIQUE,
    premiere_commande  DATE,
    derniere_commande  DATE,
    frequence          INTEGER,
    montant_net        NUMERIC(12, 2),
    recence_jours      INTEGER,
    note_r             SMALLINT CHECK (note_r BETWEEN 1 AND 5),
    note_f             SMALLINT CHECK (note_f BETWEEN 1 AND 5),
    note_m             SMALLINT CHECK (note_m BETWEEN 1 AND 5),
    segment            TEXT NOT NULL,
    mois_cohorte       DATE
);

CREATE TABLE fact_ventes (
    ligne_id       INTEGER PRIMARY KEY,
    facture        TEXT     NOT NULL,
    date           DATE     NOT NULL REFERENCES dim_date (date),
    heure          SMALLINT NOT NULL,
    produit_id     INTEGER  NOT NULL REFERENCES dim_produit (produit_id),
    client_id      INTEGER  NOT NULL REFERENCES dim_client (client_id),
    pays_id        INTEGER  NOT NULL REFERENCES dim_pays (pays_id),
    type_ligne     TEXT     NOT NULL CHECK (type_ligne IN ('Vente', 'Retour')),
    statut_client  TEXT     NOT NULL,
    quantite       INTEGER  NOT NULL,
    prix_unitaire  NUMERIC(10, 3) NOT NULL CHECK (prix_unitaire > 0),
    montant        NUMERIC(12, 2) NOT NULL
);

CREATE TABLE agg_cohortes (
    cohorte         TEXT     NOT NULL,
    cohorte_tri     INTEGER  NOT NULL,
    mois_ecoules    SMALLINT NOT NULL,
    taille_cohorte  INTEGER  NOT NULL,
    clients_actifs  INTEGER  NOT NULL,
    ca_cumule       NUMERIC(12, 2) NOT NULL,
    PRIMARY KEY (cohorte_tri, mois_ecoules)
);

-- Données INVENTÉES : le jeu d'origine ne contient pas de visites.
CREATE TABLE fact_sessions_simulees (
    date      DATE PRIMARY KEY REFERENCES dim_date (date),
    sessions  INTEGER NOT NULL
);

CREATE TABLE qualite_etl (
    regle             TEXT PRIMARY KEY,
    lignes_retirees   INTEGER NOT NULL,
    lignes_restantes  INTEGER NOT NULL
);

CREATE INDEX idx_ventes_date    ON fact_ventes (date);
CREATE INDEX idx_ventes_client  ON fact_ventes (client_id);
CREATE INDEX idx_ventes_produit ON fact_ventes (produit_id);
