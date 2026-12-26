"""Crée dashboards/apercu.html : un aperçu des résultats, lisible sans Power BI.

Lancer :  python -m src.apercu   (après src.etl_pipeline)
"""
from html import escape

import pandas as pd

from src import config

BLEU, ORANGE = "#257de0", "#f47230"


def lire(nom, **options):
    return pd.read_csv(config.DOSSIER_POWERBI / f"{nom}.csv", **options)


def nombre(x, decimales=0):
    return f"{x:,.{decimales}f}".replace(",", "\u202f").replace(".", ",")


def livres(x):
    return "£" + (nombre(x / 1e6, 2) + " M" if abs(x) >= 1e6 else nombre(x / 1e3) + " k"
                  if abs(x) >= 1e4 else nombre(x))


def pct(x, decimales=1):
    return nombre(100 * x, decimales) + " %"


def colonnes(donnees, format_valeur, hauteur=230, largeur=1180):
    """Graphique en colonnes. `donnees` : liste de (étiquette, valeur)."""
    maxi, pas = max(v for _, v in donnees), largeur / len(donnees)
    barre, svg = min(pas - 14, 56), []
    for i, (nom, v) in enumerate(donnees):
        x, h = i * pas + pas / 2, v / maxi * (hauteur - 56)
        y = hauteur - 28 - h
        svg.append(
            f'<g class="m"><title>{escape(nom)} : {format_valeur(v)}</title>'
            f'<rect x="{i*pas:.1f}" y="0" width="{pas:.1f}" height="{hauteur-28}" fill="transparent"/>'
            f'<path d="M{x-barre/2:.1f} {hauteur-28}V{y+4:.1f}q0-4 4-4H{x+barre/2-4:.1f}q4 0 4 4V{hauteur-28}z" fill="{BLEU}"/>'
            f'<text x="{x:.1f}" y="{y-7:.1f}" class="v">{format_valeur(v)}</text>'
            f'<text x="{x:.1f}" y="{hauteur-8}">{escape(nom)}</text></g>')
    return (f'<svg viewBox="0 0 {largeur} {hauteur}" role="img">{"".join(svg)}'
            f'<path d="M0 {hauteur-28}H{largeur}" stroke="#cfd3d8"/></svg>')


def groupes(donnees, noms, hauteur=250, largeur=1180):
    """Deux colonnes par mois : nouveaux et récurrents."""
    maxi, pas, svg = max(max(a, b) for _, a, b in donnees), largeur / len(donnees), []
    for i, (nom, a, b) in enumerate(donnees):
        x = i * pas + pas / 2
        for v, dx, couleur, serie in ((a, -29, BLEU, noms[0]), (b, 1, ORANGE, noms[1])):
            h = v / maxi * (hauteur - 56)
            svg.append(f'<g class="m"><title>{escape(nom)}, {serie} : {nombre(v)}</title>'
                       f'<rect x="{x+dx:.1f}" y="{hauteur-28-h:.1f}" width="28" height="{h:.1f}" fill="{couleur}"/>'
                       f'<text x="{x+dx+14:.1f}" y="{hauteur-34-h:.1f}" class="v p">{nombre(v)}</text></g>')
        svg.append(f'<text x="{x:.1f}" y="{hauteur-8}">{escape(nom)}</text>')
    legende = "".join(f'<span><i style="background:{c}"></i>{n}</span>'
                      for n, c in zip(noms, (BLEU, ORANGE)))
    return (f'<p class="leg">{legende}</p><svg viewBox="0 0 {largeur} {hauteur}" role="img">'
            f'{"".join(svg)}<path d="M0 {hauteur-28}H{largeur}" stroke="#cfd3d8"/></svg>')


def barres(donnees, format_valeur):
    """Classement horizontal."""
    maxi = max(v for _, v in donnees)
    return '<div class="hb">' + "".join(
        f'<span>{escape(n)}</span><b><i style="width:{v/maxi*78:.1f}%"></i>{format_valeur(v)}</b>'
        for n, v in donnees) + "</div>"


def carte_retention(cohortes):
    n = cohortes["mois_ecoules"].max() + 1
    html = ["<table><tr><th>Premier achat</th><th>Clients</th>",
            "".join(f"<th>{i}</th>" for i in range(n)), "</tr>"]
    for _, g in cohortes.groupby("cohorte_tri"):
        html.append(f"<tr><th>{g['cohorte'].iloc[0]}</th><td>{g['taille_cohorte'].iloc[0]}</td>")
        for _, r in g.iterrows():
            t = r["clients_actifs"] / r["taille_cohorte"]
            fond = "#f0f1f3" if r["mois_ecoules"] == 0 else f"rgba(37,125,224,{min(max(t-.1,0)/.4,1)*.65:.2f})"
            html.append(f'<td style="background:{fond}">{pct(t, 0)}</td>')
        html.append(f"<td colspan='{n-len(g)}'></td></tr>" if len(g) < n else "</tr>")
    return "".join(html) + "</table>"


def main():
    f = lire("fact_ventes", dtype={"facture": str}, parse_dates=["date"])
    d = lire("dim_date", parse_dates=["date"])
    clients, cohortes = lire("dim_client"), lire("agg_cohortes")
    v = f[f["type_ligne"] == "Vente"]
    connus = clients[clients["client_id"] > 0]
    net, brut, commandes = f["montant"].sum(), v["montant"].sum(), v["facture"].nunique()

    fd = f.merge(d[["date", "annee_mois", "annee_mois_tri"]], on="date")
    mois = fd.groupby(["annee_mois_tri", "annee_mois"])["montant"].sum()
    actifs = (fd[(fd["type_ligne"] == "Vente") & (fd["client_id"] > 0)]
              .groupby(["annee_mois_tri", "annee_mois", "statut_client"])["client_id"]
              .nunique().unstack(fill_value=0))
    top = f.merge(lire("dim_produit")).groupby("produit")["montant"].sum().nlargest(10)
    pays = f.merge(lire("dim_pays")).groupby("pays")["montant"].sum().nlargest(6)
    segments = connus.groupby("segment")["montant_net"].sum().sort_values(ascending=False)
    trois = cohortes[cohortes["mois_ecoules"] == 3]

    kpis = [("CA net", livres(net)), ("Commandes", nombre(commandes)),
            ("Panier moyen", livres(brut / commandes)),
            ("Clients identifiés", nombre(len(connus))),
            ("Taux de retour", pct((brut - net) / brut)),
            ("Taux de réachat", pct((connus["frequence"] >= 2).mean()))]
    cartes = "".join(f"<div><small>{n}</small><strong>{x}</strong></div>" for n, x in kpis)

    page = f"""<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width"><title>KPIs e-commerce : aperçu</title><style>
:root{{color-scheme:light}}*{{box-sizing:border-box}}
body{{margin:0;background:#f4f5f7;color:#191919;font:14px/1.45 "Segoe UI",system-ui,sans-serif}}
main{{max-width:1240px;margin:auto;padding:28px 20px 40px}}h1{{font-size:26px;margin:0}}
h2{{font-size:15px;margin:0 0 12px}}p{{color:#666;margin:4px 0 18px}}
.k{{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:12px}}
.k div,section{{background:#fff;border:1px solid #e4e6e9;border-radius:8px;padding:16px}}
.k small{{display:block;color:#666}}.k strong{{font-size:24px;font-weight:600}}
section{{margin-top:12px;overflow-x:auto}}.d{{display:grid;grid-template-columns:repeat(auto-fit,minmax(380px,1fr));gap:12px}}
svg{{width:100%;min-width:900px;display:block}}text{{font-size:12px;fill:#666;text-anchor:middle}}
.v{{fill:#191919;font-weight:600}}.p{{font-size:10.5px;font-weight:400}}.m:hover{{opacity:.75}}
.hb{{display:grid;grid-template-columns:minmax(110px,auto) 1fr;gap:7px 12px;font-size:12.5px;align-items:center}}
.hb b{{font-weight:600;display:flex;align-items:center;gap:8px;white-space:nowrap}}
.hb i{{height:14px;background:{BLEU};border-radius:0 4px 4px 0}}
.leg{{display:flex;gap:18px;margin:0 0 6px}}.leg i{{display:inline-block;width:10px;height:10px;margin-right:6px}}
table{{border-collapse:separate;border-spacing:2px;width:100%;font-size:12.5px;font-variant-numeric:tabular-nums}}
th{{font-weight:500;color:#666;text-align:center;white-space:nowrap}}td{{text-align:center;padding:5px;border-radius:3px}}
</style></head><body><main><h1>KPIs e-commerce</h1>
<p>Boutique en ligne britannique, du 1er décembre 2010 au 9 décembre 2011. Aperçu créé en Python, ce n'est pas une capture de Power BI.</p>
<div class="k">{cartes}</div>
<section><h2>CA net par mois (décembre 2011 s'arrête au 9)</h2>{colonnes([(m, x) for (_, m), x in mois.items()], livres)}</section>
<div class="d"><section><h2>Top 10 des produits, en CA net</h2>{barres(list(top.items()), livres)}</section>
<section><h2>Les 6 premiers pays, en part du CA net</h2>{barres([(n, x / net) for n, x in pays.items()], pct)}
<h2 style="margin-top:22px">CA net par segment de clients (RFM)</h2>{barres(list(segments.items()), livres)}</section></div>
<section><h2>Clients nouveaux et récurrents par mois</h2>{groupes([(m, r["Nouveau"], r["Récurrent"]) for (_, m), r in actifs.iterrows()], ("Nouveaux", "Récurrents"))}</section>
<section><h2>Rétention : part des clients encore actifs, par nombre de mois après le premier achat</h2>{carte_retention(cohortes)}</section>
<section><h2>Valeur moyenne d'un client 3 mois après son arrivée, par mois de premier achat</h2>{colonnes([(r.cohorte, r.ca_cumule / r.taille_cohorte) for r in trois.itertuples()], livres, 190)}</section>
</main></body></html>"""
    sortie = config.RACINE / "dashboards" / "apercu.html"
    sortie.write_text(page, encoding="utf-8")
    print("Aperçu créé :", sortie)


if __name__ == "__main__":
    main()
