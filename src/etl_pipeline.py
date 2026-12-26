"""ETL : lit le CSV brut, le nettoie et construit les tables du modèle en étoile.

Lancer :  python -m src.etl_pipeline
"""
import urllib.request

import numpy as np
import pandas as pd

from src import config

MOIS = ["Janv", "Févr", "Mars", "Avr", "Mai", "Juin",
        "Juil", "Août", "Sept", "Oct", "Nov", "Déc"]
JOURS = ["Lundi", "Mardi", "Mercredi", "Jeudi", "Vendredi", "Samedi", "Dimanche"]


# ---------- 1. EXTRACT ----------
def extraire() -> pd.DataFrame:
    """Télécharge le fichier s'il est absent, puis le lit."""
    chemin = config.FICHIER_BRUT
    if not chemin.exists():
        chemin.parent.mkdir(parents=True, exist_ok=True)
        print("Téléchargement du jeu de données (45 Mo)...")
        partiel = chemin.with_suffix(".part")
        urllib.request.urlretrieve(config.URL_SOURCE, partiel)
        partiel.replace(chemin)
    brut = pd.read_csv(
        chemin, dtype={"InvoiceNo": str, "StockCode": str, "CustomerID": str}
    )
    return brut


# ---------- 2. TRANSFORM ----------
def nettoyer(brut: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Applique les règles de nettoyage et compte les lignes retirées à chacune."""
    df = brut.rename(columns={
        "InvoiceNo": "facture", "StockCode": "code_produit",
        "Description": "produit", "Quantity": "quantite",
        "InvoiceDate": "horodatage", "UnitPrice": "prix_unitaire",
        "CustomerID": "code_client", "Country": "pays",
    }).copy()
    df["horodatage"] = pd.to_datetime(df["horodatage"], format="%m/%d/%Y %H:%M")
    df["code_produit"] = df["code_produit"].str.strip().str.upper()
    df["produit"] = df["produit"].str.strip()

    journal = [("Lignes brutes", 0, len(df))]

    def garder(masque: pd.Series, regle: str) -> None:
        nonlocal df
        avant = len(df)
        df = df[masque]
        journal.append((regle, avant - len(df), len(df)))

    garder(~df.duplicated(), "Doublons exacts")
    garder(df["prix_unitaire"] > 0, "Prix nul ou négatif (ajustements de stock, dettes)")
    garder(df["code_produit"].str.match(config.REGEX_PRODUIT),
           "Codes hors produits (port, frais bancaires, remises...)")

    df = df.copy()
    df["type_ligne"] = np.where(df["facture"].str.startswith("C"), "Retour", "Vente")
    df["montant"] = (df["quantite"] * df["prix_unitaire"]).round(2)
    df["date"] = df["horodatage"].dt.normalize()
    qualite = pd.DataFrame(journal, columns=["regle", "lignes_retirees", "lignes_restantes"])
    return df.reset_index(drop=True), qualite


def creer_dim_date(df: pd.DataFrame) -> pd.DataFrame:
    """Un calendrier continu : une ligne par jour, même sans vente."""
    d = pd.DataFrame({"date": pd.date_range(df["date"].min(), df["date"].max())})
    d["annee"] = d["date"].dt.year
    d["trimestre"] = "T" + d["date"].dt.quarter.astype(str)
    d["mois_num"] = d["date"].dt.month
    d["mois"] = d["mois_num"].map(lambda m: MOIS[m - 1])
    d["annee_mois"] = d["mois"] + " " + d["annee"].astype(str)
    d["annee_mois_tri"] = d["annee"] * 100 + d["mois_num"]
    d["jour_num"] = d["date"].dt.dayofweek + 1
    d["jour"] = d["jour_num"].map(lambda j: JOURS[j - 1])
    return d


def creer_dim_produit(df: pd.DataFrame) -> pd.DataFrame:
    """Un produit par code. Le libellé retenu est le plus fréquent."""
    libelles = (
        df.groupby(["code_produit", "produit"]).size().reset_index(name="n")
        .sort_values(["code_produit", "n", "produit"], ascending=[True, False, True])
        .drop_duplicates("code_produit")
    )
    dim = libelles[["code_produit", "produit"]].reset_index(drop=True)
    # Deux codes peuvent porter le même libellé : on ajoute alors le code.
    double = dim["produit"].duplicated(keep=False)
    dim.loc[double, "produit"] += " (" + dim["code_produit"] + ")"
    dim.insert(0, "produit_id", range(1, len(dim) + 1))
    return dim


def creer_dim_pays(df: pd.DataFrame) -> pd.DataFrame:
    dim = pd.DataFrame({"pays": sorted(df["pays"].unique())})
    dim.insert(0, "pays_id", range(1, len(dim) + 1))
    return dim


def noter(serie: pd.Series, inverse: bool = False) -> pd.Series:
    """Note de 1 à 5 selon le rang. Les valeurs égales ont la même note."""
    rang = serie.rank(method="average", pct=True, ascending=not inverse)
    return np.ceil(rang * 5).clip(1, 5).astype(int)


def segmenter(ligne: pd.Series) -> str:
    """Traduit les notes R et F en un segment compréhensible."""
    r, f = ligne["note_r"], ligne["note_f"]
    if r >= 4 and f >= 4:
        return "Champions"
    if r >= 3 and f >= 3:
        return "Fidèles"
    if r >= 4:
        return "Récents"
    if f >= 3:
        return "À risque"
    if r == 3:
        return "À relancer"
    return "Perdus"


def creer_dim_client(df: pd.DataFrame) -> pd.DataFrame:
    """Un client par ligne, avec ses indicateurs RFM."""
    connus = df[df["code_client"].notna()]
    ventes = connus[connus["type_ligne"] == "Vente"]
    reference = df["date"].max() + pd.Timedelta(days=1)

    c = ventes.groupby("code_client").agg(
        premiere_commande=("date", "min"),
        derniere_commande=("date", "max"),
        frequence=("facture", "nunique"),
    )
    c["montant_net"] = connus.groupby("code_client")["montant"].sum().round(2)
    c["recence_jours"] = (reference - c["derniere_commande"]).dt.days
    c["note_r"] = noter(c["recence_jours"], inverse=True)
    c["note_f"] = noter(c["frequence"])
    c["note_m"] = noter(c["montant_net"])
    c["segment"] = c.apply(segmenter, axis=1)
    c["mois_cohorte"] = c["premiere_commande"].dt.to_period("M").dt.to_timestamp()
    c = c.reset_index()
    c.insert(0, "client_id", range(1, len(c) + 1))

    anonyme = pd.DataFrame([{"client_id": 0, "code_client": "Anonyme", "segment": "Anonyme"}])
    c = pd.concat([anonyme, c], ignore_index=True)
    for col in ["frequence", "recence_jours", "note_r", "note_f", "note_m"]:
        c[col] = c[col].astype("Int64")
    return c


def creer_fact_ventes(df, produits, pays, clients) -> pd.DataFrame:
    f = (df.merge(produits[["produit_id", "code_produit"]], on="code_produit")
           .merge(pays, on="pays")
           .merge(clients[["client_id", "code_client", "mois_cohorte"]],
                  on="code_client", how="left"))
    # Sans code client, ou client qui n'a que des retours : client 0 "Anonyme"
    f["client_id"] = f["client_id"].fillna(0).astype(int)
    mois = f["date"].dt.to_period("M").dt.to_timestamp()
    f["statut_client"] = np.select(
        [f["client_id"] == 0, mois <= f["mois_cohorte"]],
        ["Anonyme", "Nouveau"], default="Récurrent")
    f = f.sort_values(["horodatage", "facture", "produit_id"]).reset_index(drop=True)
    f["ligne_id"] = f.index + 1
    f["heure"] = f["horodatage"].dt.hour
    return f[["ligne_id", "facture", "date", "heure", "produit_id", "client_id", "pays_id",
              "type_ligne", "statut_client", "quantite", "prix_unitaire", "montant"]]


def creer_agg_cohortes(ventes: pd.DataFrame, clients: pd.DataFrame) -> pd.DataFrame:
    """Rétention et valeur client, par cohorte et nombre de mois écoulés.

    Le dernier mois est incomplet (il s'arrête le 9 décembre 2011) : on l'exclut,
    sinon la rétention paraîtrait chuter alors que le mois n'est pas fini.
    """
    fin = ventes["date"].max()
    dernier = fin.to_period("M") if fin.is_month_end else fin.to_period("M") - 1

    v = ventes[ventes["client_id"] > 0].merge(
        clients[["client_id", "mois_cohorte"]], on="client_id")
    v["mois"] = v["date"].dt.to_period("M")
    v["cohorte"] = v["mois_cohorte"].dt.to_period("M")
    v = v[(v["mois"] <= dernier) & (v["cohorte"] <= dernier)]
    # Un retour peut précéder la première vente connue : on le compte au mois 0
    v["mois_ecoules"] = ((v["mois"].dt.year - v["cohorte"].dt.year) * 12
                         + v["mois"].dt.month - v["cohorte"].dt.month).clip(lower=0)

    actifs = (v[v["type_ligne"] == "Vente"]
              .groupby(["cohorte", "mois_ecoules"])["client_id"].nunique())
    ca = v.groupby(["cohorte", "mois_ecoules"])["montant"].sum()

    lignes = []
    for cohorte in sorted(v["cohorte"].unique()):
        taille, cumul = int(actifs[(cohorte, 0)]), 0.0
        for n in range((dernier - cohorte).n + 1):
            cumul += float(ca.get((cohorte, n), 0.0))
            lignes.append({
                "cohorte": f"{MOIS[cohorte.month - 1]} {cohorte.year}",
                "cohorte_tri": cohorte.year * 100 + cohorte.month,
                "mois_ecoules": n,
                "taille_cohorte": taille,
                "clients_actifs": int(actifs.get((cohorte, n), 0)),
                "ca_cumule": round(cumul, 2),
            })
    return pd.DataFrame(lignes)


def simuler_sessions(ventes: pd.DataFrame, dates: pd.DataFrame) -> pd.DataFrame:
    """Visites SIMULÉES, pour montrer comment calculer un taux de conversion.

    Ces chiffres sont inventés : ils ne disent rien des vraies visites du site.
    """
    alea = np.random.default_rng(config.GRAINE)
    commandes = (ventes[ventes["type_ligne"] == "Vente"].groupby("date")["facture"].nunique()
                 .reindex(dates["date"], fill_value=0).to_numpy())
    taux = alea.normal(config.TAUX_CONVERSION_SIMULE, 0.003, len(dates)).clip(0.012)
    base = alea.integers(200, 500, len(dates))
    sessions = np.where(commandes > 0, commandes / taux, base).round().astype(int)
    return pd.DataFrame({"date": dates["date"], "sessions": sessions})


def transformer(brut: pd.DataFrame) -> dict[str, pd.DataFrame]:
    df, qualite = nettoyer(brut)
    dates = creer_dim_date(df)
    produits, pays, clients = creer_dim_produit(df), creer_dim_pays(df), creer_dim_client(df)
    ventes = creer_fact_ventes(df, produits, pays, clients)
    return {
        "dim_date": dates,
        "dim_produit": produits,
        "dim_pays": pays,
        "dim_client": clients,
        "fact_ventes": ventes,
        "agg_cohortes": creer_agg_cohortes(ventes, clients),
        "fact_sessions_simulees": simuler_sessions(ventes, dates),
        "qualite_etl": qualite,
    }


# ---------- 3. LOAD (fichiers pour Power BI) ----------
def exporter(tables: dict[str, pd.DataFrame]) -> None:
    config.DOSSIER_POWERBI.mkdir(parents=True, exist_ok=True)
    for nom, table in tables.items():
        table.to_csv(config.DOSSIER_POWERBI / f"{nom}.csv", index=False,
                     encoding="utf-8", date_format="%Y-%m-%d")


def main() -> dict[str, pd.DataFrame]:
    brut = extraire()
    if len(brut) != config.LIGNES_ATTENDUES:
        print(f"Attention : {len(brut)} lignes lues, {config.LIGNES_ATTENDUES} attendues.")
    tables = transformer(brut)
    exporter(tables)
    print(tables["qualite_etl"].to_string(index=False))
    for nom, table in tables.items():
        print(f"{nom:<24}{len(table):>9} lignes")
    return tables


if __name__ == "__main__":
    main()
