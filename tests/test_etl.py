"""Tests des règles métier sur un mini jeu de données (sans internet, sans base)."""
import pandas as pd
import pytest

from src import etl_pipeline as etl


def ligne(facture, code, qte, date, prix, client="1", pays="France", nom="VASE"):
    return dict(InvoiceNo=facture, StockCode=code, Description=nom, Quantity=qte,
                InvoiceDate=date, UnitPrice=prix, CustomerID=client, Country=pays)


@pytest.fixture
def brut():
    return pd.DataFrame([
        ligne("1", "10001", 2, "1/5/2011 10:00", 5.0),
        ligne("1", "10001", 2, "1/5/2011 10:00", 5.0),              # doublon exact
        ligne("2", "10001A", 1, "2/7/2011 11:00", 20.0),            # même client, mois suivant
        ligne("C3", "10001", -1, "2/8/2011 09:00", 5.0),            # retour
        ligne("4", "POST", 1, "2/8/2011 09:00", 15.0),              # frais de port
        ligne("5", "10001", -9, "2/8/2011 09:00", 0.0, None),       # ajustement de stock
        ligne("6", "10001", 1, "2/9/2011 12:00", 5.0, None),        # client anonyme
        ligne("7", "10001", 4, "2/28/2011 12:00", 5.0, "2"),
    ])


@pytest.fixture
def tables(brut):
    return etl.transformer(brut)


def test_nettoyage_retire_les_bonnes_lignes(tables):
    assert tables["qualite_etl"]["lignes_retirees"].tolist() == [0, 1, 1, 1]
    assert len(tables["fact_ventes"]) == 5


def test_retour_est_negatif(tables):
    f = tables["fact_ventes"]
    assert f.loc[f["type_ligne"] == "Retour", "montant"].tolist() == [-5.0]


def test_ca_net(tables):
    assert tables["fact_ventes"]["montant"].sum() == 10 + 20 - 5 + 5 + 20


def test_statut_client(tables):
    f = tables["fact_ventes"].set_index("facture")["statut_client"]
    assert f["1"] == "Nouveau"
    assert f["2"] == "Récurrent"
    assert f["6"] == "Anonyme"


def test_libelles_en_double_restent_distincts(tables):
    assert tables["dim_produit"]["produit"].is_unique


def test_calendrier_sans_trou(tables):
    d = tables["dim_date"]["date"]
    assert (d.diff().dropna() == pd.Timedelta(days=1)).all()


def test_cohortes(tables):
    c = tables["agg_cohortes"].set_index(["cohorte_tri", "mois_ecoules"])
    assert c.loc[(201101, 1), "clients_actifs"] == 1      # le client 1 est revenu
    assert c.loc[(201101, 1), "ca_cumule"] == 25.0        # 10 + 20 - 5
    assert c.loc[(201102, 0), "taille_cohorte"] == 1


def test_dernier_mois_incomplet_exclu(brut):
    brut.loc[7, "InvoiceDate"] = "2/20/2011 12:00"         # février s'arrête le 20
    c = etl.transformer(brut)["agg_cohortes"]
    assert c["cohorte_tri"].unique().tolist() == [201101]


@pytest.mark.parametrize("r, f, attendu", [
    (5, 5, "Champions"), (3, 3, "Fidèles"), (5, 1, "Récents"),
    (1, 5, "À risque"), (3, 1, "À relancer"), (1, 1, "Perdus"),
])
def test_segments(r, f, attendu):
    assert etl.segmenter(pd.Series({"note_r": r, "note_f": f})) == attendu
