"""Compare PostgreSQL aux fichiers Power BI. Ignoré si la base n'est pas lancée."""
import pandas as pd
import pytest
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import OperationalError

from src import config

VENTES = config.DOSSIER_POWERBI / "fact_ventes.csv"


@pytest.fixture(scope="module")
def sql():
    moteur = create_engine(config.url_base())
    try:
        pret = inspect(moteur).has_table("fact_ventes") and VENTES.exists()
    except OperationalError:
        pret = False
    if not pret:
        pytest.skip("Base non disponible : lancer docker compose puis src.db_setup")
    blocs = (config.RACINE / "sql" / "queries.sql").read_text(encoding="utf-8").split("-- name: ")[1:]
    requetes = {b.split("\n", 1)[0].strip(): b.split("\n", 1)[1] for b in blocs}

    def lancer(nom):
        with moteur.connect() as connexion:
            return pd.read_sql(text(requetes[nom]), connexion)
    lancer.noms = list(requetes)
    return lancer


def test_toutes_les_requetes_repondent(sql):
    for nom in sql.noms:
        assert len(sql(nom)) > 0, nom


def test_ca_identique_dans_la_base_et_les_fichiers(sql):
    k, f = sql("kpis_globaux").iloc[0], pd.read_csv(VENTES, dtype={"facture": str})
    ventes = f[f["type_ligne"] == "Vente"]
    assert float(k["ca_net"]) == pytest.approx(f["montant"].sum(), abs=0.01)
    assert k["commandes"] == ventes["facture"].nunique()
    assert k["clients_actifs"] == ventes.loc[ventes["client_id"] != 0, "client_id"].nunique()


def test_retention_calculee_de_deux_facons(sql):
    a = sql("retention").set_index(["cohorte_tri", "mois_ecoules"])["clients_actifs"]
    b = (pd.read_csv(config.DOSSIER_POWERBI / "agg_cohortes.csv")
         .set_index(["cohorte_tri", "mois_ecoules"])["clients_actifs"])
    b = b[b > 0]
    assert a.sort_index().to_dict() == b.sort_index().to_dict()
