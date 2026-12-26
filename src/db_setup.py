"""Crée les tables PostgreSQL et y charge les données nettoyées.

Lancer :  python -m src.db_setup
"""
import io

from sqlalchemy import create_engine

from src import config
from src.etl_pipeline import main as lancer_etl

# Les dimensions d'abord : la table de faits y fait référence.
ORDRE = ["dim_date", "dim_produit", "dim_pays", "dim_client", "fact_ventes",
         "agg_cohortes", "fact_sessions_simulees", "qualite_etl"]


def charger(tables, moteur) -> None:
    """Tout ou rien : en cas d'erreur, l'ancienne version de la base est conservée."""
    connexion = moteur.raw_connection()
    try:
        with connexion.cursor() as curseur:
            curseur.execute((config.RACINE / "sql" / "schema.sql").read_text(encoding="utf-8"))
            for nom in ORDRE:
                tampon = io.StringIO()
                tables[nom].to_csv(tampon, index=False, date_format="%Y-%m-%d")
                tampon.seek(0)
                colonnes = ", ".join(tables[nom].columns)
                # COPY charge des centaines de milliers de lignes en quelques secondes
                curseur.copy_expert(f"COPY {nom} ({colonnes}) FROM STDIN WITH CSV HEADER", tampon)
        connexion.commit()
    except Exception:
        connexion.rollback()
        raise
    finally:
        connexion.close()


if __name__ == "__main__":
    donnees = lancer_etl()
    charger(donnees, create_engine(config.url_base()))
    print("Base PostgreSQL chargée.")
