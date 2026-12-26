"""Réglages du projet : chemins, source et règles métier."""
import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy.engine import URL

RACINE = Path(__file__).resolve().parent.parent
load_dotenv(RACINE / ".env")

FICHIER_BRUT = RACINE / "data" / "raw" / "online_retail.csv"
DOSSIER_POWERBI = RACINE / "data" / "powerbi"

# Copie CSV du jeu "Online Retail" (UCI), hébergée sur GitHub par Databricks.
URL_SOURCE = (
    "https://raw.githubusercontent.com/databricks/Spark-The-Definitive-Guide/"
    "master/data/retail-data/all/online-retail-dataset.csv"
)
LIGNES_ATTENDUES = 541_909

# Un vrai produit a un code qui commence par 5 chiffres, "DCGS" ou vaut "PADS".
# Le reste (POST, DOT, BANK CHARGES, AMAZONFEE...) correspond à des frais.
REGEX_PRODUIT = r"^(?:\d{5}|DCGS|PADS$)"

# Trafic SIMULÉ : le jeu de données ne contient aucune visite du site.
GRAINE = 42
TAUX_CONVERSION_SIMULE = 0.025


def url_base() -> URL:
    """Adresse de la base PostgreSQL, lue dans le fichier .env."""
    return URL.create(
        "postgresql+psycopg2",
        username=os.getenv("POSTGRES_USER", "ecommerce"),
        password=os.getenv("POSTGRES_PASSWORD", ""),
        host=os.getenv("POSTGRES_HOST", "localhost"),
        port=int(os.getenv("POSTGRES_PORT", "5434")),
        database=os.getenv("POSTGRES_DB", "ecommerce"),
    )
