#!/usr/bin/env python3
"""Générateur du site statique Utile Partout.

Entrées  : data/fiches.json, data/astuces.json, data/glossaire.json (schéma Muse, copier-coller direct),
           data/affichage.json (réglages d'affichage), assets/
Sortie   : site/  (site statique prêt pour Cloudflare Pages)
Usage    : python3 build.py
Ce script ne déploie rien.
"""
import html
import json
import re
import shutil
import unicodedata
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
ASSETS = ROOT / "assets"
OUT = ROOT / "site"

BASE_URL = "https://utile-partout.pages.dev"
SITE_NAME = "Utile Partout"
TAGLINE = "Les services utiles près de chez vous, partout en France."
COVERAGE = ("Pour l'instant, 24 villes sont couvertes en détail : 10 villes du Val-de-Marne et "
            "14 grandes villes en France. L'extension continue, ville par ville.")
TRANSPARENCE = "Transparence : activité de l'éditeur d'Utile Partout."

# Ordre d'affichage des villes (étape 1) : 10 villes du Val-de-Marne, puis 14 grandes villes en France.
VILLES_VAL_DE_MARNE = ["Ivry-sur-Seine", "Vincennes", "Maisons-Alfort", "Alfortville", "Vitry-sur-Seine", "Villejuif",
                       "Charenton-le-Pont", "Créteil", "Saint-Maur-des-Fossés", "Champigny-sur-Marne"]
GRANDES_VILLES = ["Paris 13e", "Lyon", "Marseille", "Toulouse", "Bordeaux", "Lille", "Nantes", "Nice",
                  "Strasbourg", "Montpellier", "Rennes", "Reims", "Le Havre", "Saint-Étienne"]
VILLES = VILLES_VAL_DE_MARNE + GRANDES_VILLES
GROUPES_VILLES = [("val-de-marne", "Val-de-Marne", VILLES_VAL_DE_MARNE),
                  ("grandes-villes", "Grandes villes en France", GRANDES_VILLES)]
CATEGORIES = {
    # nom Muse : (slug, libellé court, sous-titre, emoji, image)
    "Aide seniors et démarches": ("aide-seniors-et-demarches", "Aide seniors", "Aides et démarches", "🤝", "aide-seniors-et-demarches.svg"),
    "Services publics": ("services-publics", "Livres et services", "Médiathèques, déchèteries", "📚", "services-publics.svg"),
    "Emploi local": ("emploi-local", "Trouver du travail", "France Travail près de chez vous", "💼", "emploi-local.svg"),
    "Courses moins chères": ("courses-moins-cheres", "Marchés", "Courses moins chères", "🧺", "courses-moins-cheres.svg"),
    "Animaux": ("animaux", "Mon animal", "Vétérinaires et toilettage", "🐶", "animaux.svg"),
    "Nuisibles": ("nuisibles", "Rats et nuisibles", "Sans poison", "🛡️", "nuisibles.svg"),
}


def e(s):
    return html.escape(str(s), quote=True)


def slugify(s):
    s = unicodedata.normalize("NFD", s).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def load():
    fiches_doc = json.loads((DATA / "fiches.json").read_text(encoding="utf-8"))
    astuces_doc = json.loads((DATA / "astuces.json").read_text(encoding="utf-8"))
    affichage = json.loads((DATA / "affichage.json").read_text(encoding="utf-8"))
    g = DATA / "glossaire.json"
    glossaire_doc = json.loads(g.read_text(encoding="utf-8")) if g.exists() else {"termes": []}
    return fiches_doc, astuces_doc, affichage, glossaire_doc


MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
        "septembre", "octobre", "novembre", "décembre"]


def date_fr(d):
    """'2026-12-27' -> '27 décembre 2026' ; une date déjà en toutes lettres est gardée telle quelle."""
    if not d:
        return d
    m = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", str(d).strip())
    if not m:
        return d
    a, mo, j = (int(x) for x in m.groups())
    return f"{j} {MOIS[mo - 1]} {a}"


def phrases(texte):
    """Découpe un texte en phrases (pour afficher une astuce en paragraphes courts)."""
    if not texte:
        return []
    return [x.strip() for x in re.split(r"(?<=[.!?])\s+(?=[A-ZÀ-Ý«])", texte.strip()) if x.strip()]


# Images des astuces (le JSON de Muse ne porte pas d'image) : jamais l'image « nuisibles » pour l'astuce SMS.
IMAGES_ASTUCES = {
    "sms-arnaque-3-signes": "astuce-sms-arnaque.svg",
    "anti-arnaque-sms": "astuce-sms-arnaque.svg",
    "courses-prix-au-kilo": "astuce-prix-au-kilo.svg",
    "courses-moins-cheres": "courses-moins-cheres.svg",
    "agrandir-texte-iphone": "astuce-agrandir-texte.svg",
    "encombrants-decheteries-gratuit": "astuce-encombrants.svg",
    "mediatheques-services-gratuits-mairie": "astuce-mediatheques.svg",
    "verifier-numero-avant-rappeler": "astuce-verifier-numero.svg",
    "reconnaitre-vrai-courrier-officiel": "astuce-courrier-officiel.svg",
}
IMAGES_ASTUCES_CATEGORIE = {
    "Courses moins chères": "courses-moins-cheres.svg",
    "Aide seniors et démarches": "aide-seniors-et-demarches.svg",
}
# Anciennes adresses d'astuces déjà partagées -> redirection vers la nouvelle page.
ANCIENS_IDS_ASTUCES = {
    "sms-arnaque-3-signes": ["anti-arnaque-sms"],
    "courses-prix-au-kilo": ["courses-moins-cheres"],
    "agrandir-texte-iphone": ["whatsapp-gros-caracteres"],
}


class Ctx:
    def __init__(self, fiches_doc, astuces_doc, affichage, glossaire_doc=None):
        self.fiches = fiches_doc["fiches"]
        self.astuces = [self._astuce(a) for a in astuces_doc["astuces"]]
        self.cfg = affichage
        self.glossaire = self._glossaire((glossaire_doc or {}).get("termes", []))
        dates = sorted(f["date_verification"] for f in self.fiches if f.get("date_verification"))
        self.date_site = date_fr(dates[-1]) if dates else affichage.get("date_verification_site", "")
        self.warnings = []
        ids = [f["id"] for f in self.fiches]
        assert len(ids) == len(set(ids)), "ids de fiches en double"
        for f in self.fiches:
            if f["categorie"] not in CATEGORIES:
                # nouvelle catégorie de Muse : page générée automatiquement
                slug = slugify(f["categorie"])
                CATEGORIES[f["categorie"]] = (slug, f["categorie"], "", "📌", "accueil.svg")
                self.warnings.append(f"Nouvelle catégorie sans réglage d'affichage : {f['categorie']}")

    def villes(self):
        v = list(VILLES)
        for f in self.fiches:
            if f["ville"] not in v:
                v.append(f["ville"])
        return v

    def texte(self, s):
        if not s:
            return s
        for a, b in self.cfg.get("remplacements_vouvoiement", {}).items():
            s = s.replace(a, b)
        return s

    def date_fiche(self, f):
        return date_fr(f.get("date_verification")) or self.date_site

    @staticmethod
    def _astuce(a):
        a = dict(a)
        if not a.get("paragraphes"):
            a["paragraphes"] = phrases(a.get("texte"))
        if not a.get("image"):
            a["image"] = IMAGES_ASTUCES.get(a["id"]) or IMAGES_ASTUCES_CATEGORIE.get(a.get("categorie"), "accueil.svg")
        anciens = list(a.get("anciens_ids") or [])
        if a.get("ancien_id"):
            anciens.append(a["ancien_id"])
        anciens += ANCIENS_IDS_ASTUCES.get(a["id"], [])
        a["anciens_ids"] = [x for i, x in enumerate(anciens) if x and x != a["id"] and x not in anciens[:i]]
        return a

    @staticmethod
    def _glossaire(termes):
        """Glossaire de Muse -> liste de (motifs à chercher, explication)."""
        out = []
        for t in termes:
            terme = t.get("terme", "")
            mots = [m.strip() for m in re.split(r"/", terme) if m.strip()]
            motifs = []
            for m in mots:
                motifs.append(m)
                # « Accès PMR » : le sigle seul suffit aussi
                dernier = m.split()[-1]
                if dernier.isupper() and dernier != m:
                    motifs.append(dernier)
            out.append((motifs, t.get("explication", "")))
        return out


# ---------------------------------------------------------------- gabarit
def page(ctx, *, title, description, body, depth, canonical, nav="accueil", cta="", extra_head="", body_class=""):
    p = "../" * depth
    classes = " ".join(c for c in ("has-cta" if cta else "", body_class) if c)
    cls = f' class="{classes}"' if classes else ""
    nav_html = (
        f'<nav class="bottomnav" aria-label="Navigation principale">'
        f'<a class="{"on" if nav == "accueil" else ""}" href="{p}index.html"{" aria-current=\"page\"" if nav == "accueil" else ""}><span aria-hidden="true">⌂</span> Accueil</a>'
        f'<a class="{"on" if nav == "astuces" else ""}" href="{p}astuces/index.html"{" aria-current=\"page\"" if nav == "astuces" else ""}><span aria-hidden="true">💡</span> Astuces</a>'
        f'</nav>'
    )
    return f"""<!doctype html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="theme-color" content="#fffaf5">
<title>{e(title)}</title>
<meta name="description" content="{e(description)}">
<link rel="canonical" href="{BASE_URL}/{canonical}">
<link rel="icon" href="{p}img/favicon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="{p}img/apple-touch-icon.png">
<link rel="manifest" href="{p}manifest.json">
<link rel="stylesheet" href="{p}style.css">
<link rel="stylesheet" href="{p}recherche.css">
<link rel="stylesheet" href="{p}theme-flairat.css">
<link rel="stylesheet" href="{p}palette-claire.css">
<script src="{p}mode-senior.js"></script>
<script src="{p}filtre-villes.js" defer></script>
<script src="{p}recherche-globale.js" defer></script>
{extra_head}</head>
<body{cls}>
<a class="skip" href="#contenu">Aller au contenu</a>
{body}
<footer>
<p>Informations publiques vérifiées le {e(ctx.date_site)}, à confirmer avant de vous déplacer.</p>
<p>Images : illustrations, pas des photos des lieux.</p>
<p><a class="footer-link" href="{p}mentions-legales.html">Mentions légales</a></p>
</footer>
{cta}
{nav_html}
</body>
</html>
"""


def hero(ctx, depth, h1, sub="", img=None, img_alt="Illustration"):
    p = "../" * depth
    h = (f'<header class="hero"><div class="hero-in">'
         f'<div class="hero-bar"><a class="brand" href="{p}index.html"><img src="{p}img/logo.svg" alt="" width="52" height="52"><span>{SITE_NAME}</span></a>'
         f'<button type="button" class="recherche-ouvrir" data-recherche-ouvrir aria-haspopup="dialog" aria-controls="recherche-globale">'
         f'<svg class="rg-loupe" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" aria-hidden="true" focusable="false"><circle cx="10.5" cy="10.5" r="6.5"/><path d="M15.5 15.5L21 21"/></svg>'
         f'Recherche</button></div>'
         f'<h1>{h1}</h1>')
    if sub:
        h += f'<p>{sub}</p>'
    if img:
        h += f'<img class="hero-img" src="{p}img/{img}" alt="{e(img_alt)}">'
    return h + '</div></header>'


def retour(href, label="← Retour"):
    return f'<a class="retour" href="{href}">{label}</a>'


# ---------------------------------------------------------------- fiches
def tel_href(tel):
    digits = re.sub(r"[^0-9+]", "", tel)
    return "tel:" + digits


def maps_query(q):
    return "https://www.google.com/maps/search/?api=1&query=" + quote(q)


def maps_href(f):
    # Lot 1 : adresse GPS précise fournie par Muse ; sinon ancien format (nom + adresse)
    q = (f.get("adresse_gps") or "").strip() or f"{f['nom']}, {f['adresse_ou_zone']}"
    return maps_query(q)


def adresse_generique(ctx, adr):
    # adresse trop générique : seulement un code postal et/ou une ville
    villes = "|".join(re.escape(v) for v in ctx.villes())
    return bool(re.fullmatch(rf"(\d{{5}}\s*)?({villes})?", adr, flags=re.I))


def a_itineraire(ctx, f):
    """Bouton « Y aller » global : jamais pour l'éditeur, jamais sans adresse postale précise."""
    if est_editeur(ctx, f):
        return False
    if "adresse_gps" in f:
        # schéma Lot 1 : Muse met adresse_gps à null quand aucune adresse précise n'existe
        gps = (f.get("adresse_gps") or "").strip()
        return bool(gps) and not adresse_generique(ctx, gps)
    if f["id"] in ctx.cfg.get("sans_itineraire", {}):
        return False
    adr = (f.get("adresse_ou_zone") or "").strip()
    return bool(adr) and not adresse_generique(ctx, adr)


def lieux(f):
    return [l for l in (f.get("lieux") or []) if isinstance(l, dict)]


def lieu_gps(ctx, l):
    gps = (l.get("adresse_gps") or "").strip()
    return gps if gps and not adresse_generique(ctx, gps) else ""


def liste_lieux(ctx, f):
    ls = lieux(f)
    if not ls:
        return ""
    items = []
    for l in ls:
        gps = lieu_gps(ctx, l)
        adr = gps or (l.get("adresse_texte") or "").strip()
        h = f'<li><strong>{e(l.get("nom") or "Lieu")}</strong>'
        if adr:
            h += f'<br><span aria-hidden="true">📍</span> {e(adr)}'
        if l.get("jours"):
            h += f'<br><span aria-hidden="true">🕒</span> Jours : {e(l["jours"])}'
        if gps:
            h += (f'<br><a class="go lieu-go" href="{maps_query(gps)}" rel="noopener">'
                  f'<span aria-hidden="true">🧭</span> Y aller : {e(l.get("nom") or "ce lieu")}</a>')
        else:
            h += '<br><span class="zone">Pas d\'adresse précise : pas d\'itinéraire proposé pour ce lieu.</span>'
        items.append(h + "</li>")
    return ('<h3><span aria-hidden="true">📍</span> Les lieux</h3>'
            '<ul class="lieux">' + "".join(items) + "</ul>")


def note_zone(ctx, f):
    return ctx.cfg.get("sans_itineraire", {}).get(f["id"])


def est_editeur(ctx, f):
    return f["id"] == ctx.cfg.get("fiche_editeur")


def boutons(ctx, f, depth):
    p = "../" * depth
    out = []
    tel = f.get("telephone_public")
    if tel:
        out.append(f'<a class="call" href="{tel_href(tel)}"><span aria-hidden="true">📞</span> Appeler</a>')
    else:
        out.append('<span class="nophone">Pas de téléphone public</span>')
    if a_itineraire(ctx, f):
        out.append(f'<a class="go" href="{maps_href(f)}" rel="noopener"><span aria-hidden="true">🧭</span> Y aller</a>')
    return "".join(out)


def carte(ctx, f, depth):
    p = "../" * depth
    slug, court, _, emoji, img = CATEGORIES[f["categorie"]]
    desc = ctx.texte(f.get("description") or "")
    href = f"{p}fiches/{f['id']}.html"
    noms_lieux = " ".join(str(l.get("nom") or "") for l in lieux(f))
    search = " ".join(str(x) for x in [f["nom"], f["ville"], f["categorie"], f.get("adresse_ou_zone"), desc, f.get("mots_cles"), noms_lieux] if x)
    transp = f'<p class="transp">{e(TRANSPARENCE)}</p>' if est_editeur(ctx, f) else ""
    zone = ""
    if not a_itineraire(ctx, f) and f.get("adresse_ou_zone"):
        if lieux(f):
            zone = (f'<p class="zone"><span aria-hidden="true">📍</span> {e(f["adresse_ou_zone"])}'
                    f'<br>Plusieurs lieux : les adresses et les itinéraires sont sur la fiche.</p>')
        else:
            zone = f'<p class="zone"><span aria-hidden="true">📍</span> Zone : {e(f["adresse_ou_zone"])}</p>'
    return f"""<article class="card fiche-card" data-city="{e(f['ville'])}" data-cat="{e(f['categorie'])}" data-search="{e(search)}">
<div class="pic"><img src="{p}img/{img}" alt="" loading="lazy"><span class="badge"><span aria-hidden="true">{emoji}</span> {e(court)}</span><span class="illus">Illustration</span></div>
<div class="body"><h3><a href="{href}">{e(f['nom'])}</a></h3><p class="where"><span aria-hidden="true">📍</span> {e(f['ville'])}</p><p class="desc">{e(desc)}</p>{transp}{zone}
<div class="actions">{boutons(ctx, f, depth)}</div>
<p class="more"><a href="{href}">Voir la fiche →</a></p></div></article>"""


def horaires_fiche(f):
    return f.get("horaires") or f.get("horaires_texte_brut")


DIVERGENCE_RE = re.compile(r"diverg|contradic", re.I)


def note_divergence(ctx, f):
    """Note de divergence de Muse (champ note_verification), affichée sur la fiche
    (décision de Flai du 27 décembre 2026). Classe attendue par theme-flairat.css."""
    nv = (f.get("note_verification") or "").strip()
    if not nv or not DIVERGENCE_RE.search(nv):
        return ""
    # mentions techniques internes retirées de l'affichage (adresse_gps, null)
    nv = re.sub(r"\s*\((?:adresse_gps|horaires|telephone_public)[^)]*\)", "", nv)
    nv = re.sub(r"\s*:\s*null\b", "", nv)
    nv = re.sub(r"\bnull\b", "non indiqué", nv)
    nv = nv.replace("adresse_gps", "adresse")
    return (f'<p class="fiche-divergence-note"><strong>Note sur les informations.</strong> '
            f'{e(ctx.texte(nv))}</p>')


def source_fiche(f):
    if "source_officielle" in f:
        return f.get("source_officielle")
    return f.get("source")


def sigles_presents(ctx, f):
    texte = " ".join(str(f.get(k) or "") for k in ("nom", "description", "horaires", "horaires_texte_brut", "adresse_ou_zone"))
    res = []
    if ctx.glossaire:
        for motifs, expl in ctx.glossaire:
            for m in motifs:
                flags = 0 if m.isupper() or any(w.isupper() for w in m.split()) else re.I
                if re.search(rf"\b{re.escape(m)}\b", texte, flags=flags):
                    res.append(expl)
                    break
        return res
    for sigle, expl in ctx.cfg.get("sigles", {}).items():
        if re.search(rf"\b{re.escape(sigle)}\b", texte, flags=re.I if sigle.islower() else 0):
            res.append(expl)
    return res


def page_fiche(ctx, f):
    slug, court, _, emoji, img = CATEGORIES[f["categorie"]]
    desc = ctx.texte(f.get("description") or "")
    parts = [retour(f"../categories/{slug}.html", "← Retour")]
    art = [f'<article class="panel card fiche"><p class="where"><span aria-hidden="true">{emoji}</span> <a href="../categories/{slug}.html">{e(f["categorie"])}</a> · <span aria-hidden="true">📍</span> {e(f["ville"])}</p>',
           f'<h2>{e(f["nom"])}</h2>']
    if est_editeur(ctx, f):
        art.append(f'<p class="transp">{e(TRANSPARENCE)}</p>')
    # Boutons « Appeler / Y aller » dans le flux normal de la carte, sous le titre,
    # avant la description et les horaires (plus de boutons flottants qui cachaient le texte).
    art.append(f'<div class="actions fiche-actions">{boutons(ctx, f, 1)}</div>')
    art.append(f'<p class="lead">{e(desc)}</p>')
    hor = horaires_fiche(f)
    if hor and hor != f.get("description"):
        art.append(f'<p><strong><span aria-hidden="true">🕒</span> Horaires :</strong><br>{e(ctx.texte(hor))}</p>')
    nd = note_divergence(ctx, f)
    if nd:
        art.append(nd)
    ls = lieux(f)
    if f.get("adresse_ou_zone"):
        label = "Adresse" if a_itineraire(ctx, f) else "Zone"
        art.append(f'<p><strong><span aria-hidden="true">📍</span> {label} :</strong><br>{e(f["adresse_ou_zone"])}</p>')
        if ls:
            art.append(liste_lieux(ctx, f))
        else:
            nz = note_zone(ctx, f)
            if nz and not a_itineraire(ctx, f):
                art.append(f'<p class="zone">{e(nz)}</p>')
    tel = f.get("telephone_public")
    if tel:
        art.append(f'<p><strong><span aria-hidden="true">📞</span> Téléphone :</strong><br><a class="tel" href="{tel_href(tel)}">{e(tel)}</a></p>')
    else:
        art.append('<p><strong><span aria-hidden="true">📞</span> Téléphone :</strong><br><span class="nophone-box">Pas de téléphone public</span></p>')
    sig = sigles_presents(ctx, f)
    if sig:
        art.append('<div class="aide"><h3>Les mots expliqués</h3><ul>' + "".join(f"<li>{e(s)}</li>" for s in sig) + "</ul></div>")
    src = source_fiche(f)
    src_html = ""
    if src:
        rel = "nofollow noopener" if est_editeur(ctx, f) else "noopener"
        src_html = f' Source publique : <a href="{e(src)}" rel="{rel}">Voir la source</a>.'
    elif "source_officielle" in f:
        src_html = " Aucune source officielle propre identifiée : informations à confirmer."
    date = ctx.date_fiche(f)
    art.append(f'<p class="small src">Vérifié le {e(date)}.{src_html} Horaires et informations à confirmer auprès du service. Aucun avis client affiché. Image ci-dessus : illustration, pas une photo du lieu.</p>')
    if est_editeur(ctx, f) and src:
        art.append(f'<p class="more"><a href="{e(src)}" rel="nofollow noopener">Visiter le site de Flairat</a></p>')
    art.append("</article>")
    parts.append("".join(art))
    body = hero(ctx, 1, e(f["nom"]), f'{e(f["ville"])}', img) + '<main id="contenu">' + "".join(parts) + "</main>"

    return page(ctx, title=f"{f['nom']} | {SITE_NAME}", description=f"{f['nom']} à {f['ville']}. Adresse, téléphone et source.",
                body=body, depth=1, canonical=f"fiches/{f['id']}.html", nav="", body_class="fiche")


# ---------------------------------------------------------------- accueil
def page_accueil(ctx):
    villes = ctx.villes()
    counts = {v: sum(1 for f in ctx.fiches if f["ville"] == v) for v in villes}
    def city_btn(v):
        return (f'<button type="button" class="city" data-city="{e(v)}" data-nom="{e(slugify(v).replace("-", " "))}" aria-pressed="false">'
                f'<span aria-hidden="true">📍</span> {e(v)}</button>')
    groupes = []
    restantes = list(villes)
    for gid, titre, membres in GROUPES_VILLES:
        dans = [v for v in villes if v in membres]
        restantes = [v for v in restantes if v not in membres]
        if dans:
            groupes.append((gid, titre, dans))
    if restantes:
        groupes.append(("autres-villes", "Autres villes", restantes))
    # Une seule liste .cities : filtre-villes.js (Claude) pose un filtre sur chaque .cities.
    # Les groupes restent visibles sous forme de titres .city-group.city-group-title.
    city_btns = ('<div class="cities" id="liste-villes">' + "".join(
        f'<h3 class="city-group city-group-title" data-group="{gid}" id="g-{gid}">{e(titre)} '
        f'<small>({len(dans)} ville{"s" if len(dans) > 1 else ""})</small></h3>'
        + "".join(city_btn(v) for v in dans)
        for gid, titre, dans in groupes) + '</div>')
    need_btns = "".join(
        f'<button type="button" class="need" data-cat="{e(cat)}" aria-pressed="false"><span aria-hidden="true">{emoji}</span> {e(court)}</button>'
        for cat, (slug, court, sous, emoji, img) in CATEGORIES.items())
    cat_links = "".join(
        f'<li><a href="categories/{slug}.html">{e(cat)} →</a></li>' for cat, (slug, *_) in CATEGORIES.items())
    cards = "\n".join(carte(ctx, f, 0) for f in ctx.fiches)
    tips = "\n".join(tip_lien(a, 0) for a in ctx.astuces)
    n = len(ctx.fiches)
    body = hero(ctx, 0, "Que cherchez-vous ?", e(TAGLINE), "accueil.svg") + f"""
<main id="contenu">
<section aria-labelledby="s1" id="etape1"><h2 class="step" id="s1">1. Dans quelle ville êtes&#8209;vous ?</h2>
{city_btns}
<p class="coverage">{e(COVERAGE)}</p></section>
<section aria-labelledby="s2" id="etape2"><h2 class="step" id="s2">2. Que cherchez-vous ?</h2>
<div class="needs">{need_btns}</div>
<details class="catlinks-wrap"><summary class="hint">Voir les pages par besoin</summary><ul class="catlinks">{cat_links}</ul></details>
</section>
<section aria-labelledby="s3" id="etape3"><h2 class="step" id="s3">3. Appelez ou allez-y</h2>
<p class="hint">Choisissez une ville ou un besoin, ou faites une recherche. Les fiches s'affichent ici.</p>
<button type="button" class="btn light" id="tout">Voir les {n} fiches</button>
<div id="resultats" hidden>
<p class="count" id="count" aria-live="polite"></p>
<div class="grid" id="fiches">
{cards}
</div>
<p class="noresult" id="noresult">Rien trouvé.<br>Essayez un autre mot ou touchez « Recommencer ».</p>
<button type="button" class="btn" id="reset">↺ Recommencer</button>
</div>
<noscript><p class="hint">Sans JavaScript, ouvrez une page par besoin ci-dessus ou <a href="toutes-les-fiches.html">la liste des {n} fiches</a>.</p></noscript>
</section>
<section id="astuces" aria-labelledby="sa"><h2 class="step" id="sa">Astuces simples</h2>
{tips}
<p class="more"><a href="astuces/index.html">Voir toutes les astuces →</a></p></section>
</main>"""
    return page(ctx, title=f"Que cherchez-vous ? | {SITE_NAME}", description=TAGLINE, body=body, depth=0,
                canonical="", extra_head='<script src="accueil.js" defer></script>\n<noscript><style>#resultats[hidden]{display:block!important}</style></noscript>\n')


def page_toutes(ctx):
    cards = "\n".join(carte(ctx, f, 0) for f in ctx.fiches)
    body = hero(ctx, 0, f"Les {len(ctx.fiches)} fiches", e(TAGLINE)) + f'<main id="contenu">{retour("index.html")}<p class="count">{len(ctx.fiches)} services</p><div class="grid">{cards}</div></main>'
    return page(ctx, title=f"Toutes les fiches | {SITE_NAME}", description="Toutes les fiches d'Utile Partout.", body=body, depth=0, canonical="toutes-les-fiches.html", nav="")


def page_categorie(ctx, cat):
    slug, court, sous, emoji, img = CATEGORIES[cat]
    fiches = [f for f in ctx.fiches if f["categorie"] == cat]
    cards = "\n".join(carte(ctx, f, 1) for f in fiches)
    autres = "".join(f'<li><a href="{s}.html">{e(c)} →</a></li>' for c, (s, *_) in CATEGORIES.items() if c != cat)
    n = len(fiches)
    body = hero(ctx, 1, f'<span aria-hidden="true">{emoji}</span> {e(cat)}', f"{n} fiche{'s' if n > 1 else ''}") + f"""
<main id="contenu">{retour("../index.html")}
<p class="count">{n} fiche{'s' if n > 1 else ''}</p>
<div class="grid">{cards}</div>
<section aria-labelledby="autres"><h2 class="step" id="autres">Autres besoins</h2><ul class="catlinks">{autres}</ul></section>
</main>"""
    return page(ctx, title=f"{cat} | {SITE_NAME}", description=f"{cat} : les fiches vérifiées d'Utile Partout.", body=body, depth=1, canonical=f"categories/{slug}.html", nav="")


# ---------------------------------------------------------------- astuces
def tip_lien(a, depth):
    p = "../" * depth
    return (f'<a class="tip" href="{p}astuces/{a["id"]}.html"><img src="{p}img/{a["image"]}" alt="" loading="lazy">'
            f'<span><strong>{e(a["titre"])}</strong><span class="sub">{e(a["accroche"])}</span></span></a>')


def page_astuces(ctx):
    tips = "\n".join(tip_lien(a, 1) for a in ctx.astuces)
    body = hero(ctx, 1, "Astuces simples", "Des conseils courts et pratiques.") + f'<main id="contenu">{retour("../index.html")}{tips}</main>'
    return page(ctx, title=f"Astuces simples | {SITE_NAME}", description="Astuces simples d'Utile Partout.", body=body, depth=1, canonical="astuces/index.html", nav="astuces")


def page_astuce(ctx, a):
    paras = "".join(f"<p>{e(ctx.texte(p))}</p>" for p in a["paragraphes"])
    meta = ""
    if a.get("date_verification") or a.get("source_officielle"):
        bits = []
        if a.get("date_verification"):
            bits.append(f"Vérifié le {e(date_fr(a['date_verification']))}.")
        if a.get("source_officielle"):
            bits.append(f'Source publique : <a href="{e(a["source_officielle"])}" rel="noopener">Voir la source</a>.')
        if a.get("source_complementaire"):
            bits.append(f'<a href="{e(a["source_complementaire"])}" rel="noopener">Source complémentaire</a>.')
        meta = f'<p class="small src">{" ".join(bits)}</p>'
    autres = "".join(tip_lien(b, 1) for b in ctx.astuces if b["id"] != a["id"])
    body = hero(ctx, 1, e(a["titre"]), "", a["image"]) + f"""
<main id="contenu">{retour("index.html", "← Retour aux astuces")}
<article class="panel card">{paras}{meta}</article>
<section aria-labelledby="autres"><h2 class="step" id="autres">Autres astuces</h2>{autres}</section>
</main>"""
    return page(ctx, title=f"{a['titre']} | {SITE_NAME}", description=a["accroche"], body=body, depth=1, canonical=f"astuces/{a['id']}.html", nav="astuces")


# ---------------------------------------------------------------- mentions, 404
def page_mentions(ctx):
    body = hero(ctx, 0, "Mentions légales", "Éditeur, hébergeur et transparence.") + f"""
<main id="contenu">{retour("index.html")}
<section class="panel card">
<h2>Éditeur</h2>
<p>{SITE_NAME} est édité par <strong>Flairat</strong>, entreprise individuelle dont le siège est à Ivry-sur-Seine (94200).</p>
<h2>Hébergeur</h2>
<p><strong>Cloudflare, Inc.</strong> (Cloudflare Pages), 101 Townsend Street, San Francisco, CA 94107, États-Unis. Site : <a href="https://www.cloudflare.com" rel="noopener">cloudflare.com</a>.</p>
<h2>À propos des informations</h2>
<p>{SITE_NAME} est un annuaire d'informations publiques vérifiées. Chaque fiche indique sa source et sa date de vérification. Ces informations sont à confirmer avant tout déplacement, car un horaire, un numéro ou une adresse peut changer.</p>
<p>Les images sont des illustrations génériques, pas des photos des commerces ou services listés.</p>
<p class="coverage">{e(COVERAGE)}</p>
<h2>Données personnelles</h2>
<p>Aucune donnée personnelle n'est collectée : pas de compte, pas de formulaire, pas de cookie publicitaire, pas de traceur. La newsletter est désactivée.</p>
<h2>Publicité et transparence</h2>
<p>Aucun lien affilié ni sponsoring actif sur cette version. Tout futur contenu affilié ou sponsorisé portera la mention « Publicité » ou « Collaboration commerciale », claire et visible.</p>
<p>La fiche Flairat concerne l'activité de l'éditeur : elle porte la mention « {e(TRANSPARENCE)} ».</p>
<h2>Correction ou retrait</h2>
<p>Un professionnel listé qui souhaite corriger ou retirer sa fiche peut passer par le site de l'éditeur : <a href="https://flairat.fr" rel="nofollow noopener">flairat.fr</a>.</p>
</section></main>"""
    return page(ctx, title=f"Mentions légales | {SITE_NAME}", description="Éditeur, hébergeur et transparence d'Utile Partout.", body=body, depth=0, canonical="mentions-legales.html", nav="")


def page_404(ctx):
    body = hero(ctx, 0, "Page introuvable", "Cette page n'existe pas ou a changé d'adresse.") + f"""
<main id="contenu"><section class="panel card"><p class="lead">Pas d'inquiétude : vous pouvez revenir à l'accueil pour choisir votre ville et votre besoin.</p>
<a class="btn" href="/index.html">← Retour à l'accueil</a>
<a class="btn light" href="/astuces/index.html">Voir les astuces</a></section></main>"""
    h = page(ctx, title=f"Page introuvable | {SITE_NAME}", description="Page introuvable.", body=body, depth=0, canonical="404.html", nav="",
             extra_head='<meta name="robots" content="noindex">\n')
    # 404 peut être servie à n'importe quelle profondeur : liens absolus
    h = h.replace('href="img/', 'href="/img/').replace('href="style.css"', 'href="/style.css"').replace('href="theme-flairat.css"', 'href="/theme-flairat.css"').replace('href="palette-claire.css"', 'href="/palette-claire.css"').replace('src="mode-senior.js"', 'src="/mode-senior.js"').replace('src="filtre-villes.js"', 'src="/filtre-villes.js"').replace('href="recherche.css"', 'href="/recherche.css"').replace('src="recherche-globale.js"', 'src="/recherche-globale.js"').replace('href="manifest.json"', 'href="/manifest.json"')
    h = h.replace('href="index.html"', 'href="/index.html"').replace('href="astuces/index.html"', 'href="/astuces/index.html"').replace('href="mentions-legales.html"', 'href="/mentions-legales.html"')
    return h


def page_newsletter(ctx):
    """Ancienne adresse /newsletter.html (liens déjà partagés) : pas d'impasse, pas de collecte."""
    body = hero(ctx, 0, "Newsletter", "La newsletter n'est pas ouverte.") + """
<main id="contenu"><section class="panel card"><p class="lead">La newsletter est désactivée : aucune adresse e-mail n'est demandée ni conservée.</p>
<a class="btn" href="index.html">← Retour à l'accueil</a></section></main>"""
    return page(ctx, title=f"Newsletter | {SITE_NAME}", description="La newsletter n'est pas ouverte.", body=body, depth=0,
                canonical="newsletter.html", nav="", extra_head='<meta name="robots" content="noindex">\n')


# ---------------------------------------------------------------- fichiers annexes
def index_recherche(ctx):
    """Index statique léger pour la recherche globale : villes, services, fiches, astuces."""
    items = []
    for v in ctx.villes():
        items.append({"k": "ville", "t": v, "u": "index.html?ville=" + quote(v)})
    for cat, (slug, court, sous, *_) in CATEGORIES.items():
        items.append({"k": "service", "t": cat, "q": " ".join(x for x in (court, sous) if x), "d": " · ".join(x for x in (court, sous) if x and x != cat),
                      "u": f"categories/{slug}.html"})
    for f in ctx.fiches:
        lieux_noms = " ".join(str(l.get("nom") or "") for l in lieux(f))
        items.append({"k": "fiche", "t": f["nom"], "d": f'{f["ville"]} · {f["categorie"]}', "u": f"fiches/{f['id']}.html",
                      "q": " ".join(str(x) for x in (f.get("description"), f.get("mots_cles"), f.get("adresse_ou_zone"), lieux_noms) if x)})
    for a in ctx.astuces:
        items.append({"k": "astuce", "t": a["titre"], "u": f"astuces/{a['id']}.html",
                      "q": " ".join(str(x) for x in (a.get("accroche"), a.get("categorie")) if x)})
    return json.dumps(items, ensure_ascii=False, separators=(",", ":"))


def sitemap(ctx):
    urls = ["", "toutes-les-fiches.html", "mentions-legales.html", "astuces/index.html"]
    urls += [f"astuces/{a['id']}.html" for a in ctx.astuces]
    urls += [f"categories/{s}.html" for s, *_ in CATEGORIES.values()]
    urls += [f"fiches/{f['id']}.html" for f in ctx.fiches]
    lines = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    lines += [f"<url><loc>{BASE_URL}/{u}</loc></url>" for u in urls]
    lines.append("</urlset>")
    return "\n".join(lines) + "\n"


def manifest():
    return json.dumps({
        "name": SITE_NAME,
        "short_name": SITE_NAME,
        "description": TAGLINE,
        "lang": "fr",
        "start_url": "/",
        "scope": "/",
        "display": "standalone",
        "background_color": "#fffaf5",
        "theme_color": "#fffaf5",
        "icons": [
            {"src": "/img/favicon.svg", "sizes": "any", "type": "image/svg+xml"},
            {"src": "/img/apple-touch-icon.png", "sizes": "180x180", "type": "image/png"},
            {"src": "/img/icon-512.png", "sizes": "512x512", "type": "image/png"},
        ],
    }, ensure_ascii=False, indent=2) + "\n"


def main():
    fiches_doc, astuces_doc, affichage, glossaire_doc = load()
    ctx = Ctx(fiches_doc, astuces_doc, affichage, glossaire_doc)
    if OUT.exists():
        shutil.rmtree(OUT)
    for d in ("img", "fiches", "categories", "astuces"):
        (OUT / d).mkdir(parents=True)

    for f in sorted((ASSETS / "img").iterdir()):
        shutil.copy2(f, OUT / "img" / f.name)
    shutil.copy2(ASSETS / "css" / "style.css", OUT / "style.css")
    shutil.copy2(ASSETS / "css" / "theme-flairat.css", OUT / "theme-flairat.css")
    shutil.copy2(ASSETS / "css" / "palette-claire.css", OUT / "palette-claire.css")
    shutil.copy2(ASSETS / "css" / "recherche.css", OUT / "recherche.css")
    shutil.copy2(ASSETS / "js" / "recherche-globale.js", OUT / "recherche-globale.js")
    shutil.copy2(ASSETS / "js" / "mode-senior.js", OUT / "mode-senior.js")
    shutil.copy2(ASSETS / "js" / "filtre-villes.js", OUT / "filtre-villes.js")
    shutil.copy2(ASSETS / "js" / "accueil.js", OUT / "accueil.js")

    w = lambda rel, content: (OUT / rel).write_text(content, encoding="utf-8")
    w("index.html", page_accueil(ctx))
    w("toutes-les-fiches.html", page_toutes(ctx))
    for f in ctx.fiches:
        w(f"fiches/{f['id']}.html", page_fiche(ctx, f))
    for cat, (slug, *_) in CATEGORIES.items():
        w(f"categories/{slug}.html", page_categorie(ctx, cat))
    w("astuces/index.html", page_astuces(ctx))
    for a in ctx.astuces:
        w(f"astuces/{a['id']}.html", page_astuce(ctx, a))
    # anciennes adresses d'astuces -> nouvelle page (même site)
    ids_actuels = {a["id"] for a in ctx.astuces}
    for a in ctx.astuces:
        for ancien in a.get("anciens_ids", []):
            if ancien in ids_actuels:
                continue
            w(f"astuces/{ancien}.html",
              f'<!doctype html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{e(a["titre"])} | {SITE_NAME}</title>'
              f'<link rel="canonical" href="{BASE_URL}/astuces/{a["id"]}.html"><meta http-equiv="refresh" content="0;url={a["id"]}.html"><link rel="stylesheet" href="../style.css"><link rel="stylesheet" href="../theme-flairat.css"><link rel="stylesheet" href="../palette-claire.css"><script src="../mode-senior.js"></script></head>'
              f'<body><main id="contenu"><h1>{e(a["titre"])}</h1><p><a class="retour" href="{a["id"]}.html">Ouvrir l\'astuce : {e(a["titre"])}</a></p></main></body></html>\n')
    w("mentions-legales.html", page_mentions(ctx))
    w("404.html", page_404(ctx))
    w("newsletter.html", page_newsletter(ctx))
    w("robots.txt", f"User-agent: *\nAllow: /\nSitemap: {BASE_URL}/sitemap.xml\n")
    w("sitemap.xml", sitemap(ctx))
    w("manifest.json", manifest())
    w("recherche-index.json", index_recherche(ctx))
    w("_headers", "/*\n  X-Content-Type-Options: nosniff\n  Referrer-Policy: strict-origin-when-cross-origin\n  X-Frame-Options: DENY\n")
    n_pages = len(list(OUT.rglob("*.html")))
    print(f"Site généré dans {OUT} : {n_pages} pages HTML, {len(ctx.fiches)} fiches, {len(CATEGORIES)} catégories, {len(ctx.astuces)} astuces.")
    for x in ctx.warnings:
        print("Attention :", x)


if __name__ == "__main__":
    main()
