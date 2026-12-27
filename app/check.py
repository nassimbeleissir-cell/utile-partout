#!/usr/bin/env python3
"""Vérifications locales du site généré (site/). Ne déploie rien.
Usage : python3 check.py   (code de sortie 1 si un contrôle échoue)"""
import html as _html
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlparse

ROOT = Path(__file__).resolve().parent
SITE = ROOT / "site"
errors, notes = [], []


def fail(msg):
    errors.append(msg)


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.refs, self.ids = [], set()

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if "id" in a:
            self.ids.add(a["id"])
        for k in ("href", "src"):
            if k in a and a[k] is not None:
                self.refs.append((tag, k, a[k]))
        if tag == "meta" and a.get("http-equiv", "").lower() == "refresh":
            m = re.search(r"url=(.+)$", a.get("content", ""), flags=re.I)
            if m:
                self.refs.append((tag, "refresh", m.group(1).strip()))


files = [p for p in SITE.rglob("*") if p.is_file()]
text_files = [p for p in files if p.suffix in (".html", ".css", ".js", ".json", ".xml", ".txt", ".svg", "") ]

# 1. ancien nom
bad = 0
for p in text_files:
    s = p.read_text(encoding="utf-8", errors="replace")
    for pat in (r"utile\s*94", r"utile94", r"utile-94", r"utile_94"):
        for m in re.finditer(pat, s, flags=re.I):
            bad += 1
            fail(f"Ancien nom dans {p.relative_to(SITE)} : {m.group(0)!r}")
    if re.search(r'class="dot"[^>]*>\s*94\s*<', s) or re.search(r">\s*94\s*</span>", s):
        bad += 1
        fail(f"Pastille 94 dans {p.relative_to(SITE)}")
notes.append(f"Occurrences de l'ancien nom / pastille 94 : {bad}")

# 2. mentions interdites
for p in text_files:
    s = p.read_text(encoding="utf-8", errors="replace")
    for mot in ("revenu passif", "cash machine", "beleissir", "brouillon", "stop, on vérifie", "newsletter</a>"):
        if mot in s.lower():
            fail(f"Mention interdite « {mot} » dans {p.relative_to(SITE)}")

# 3. liens internes
pages = {}
broken = 0
nlinks = 0
for p in SITE.rglob("*.html"):
    lp = Links()
    lp.feed(p.read_text(encoding="utf-8"))
    pages[p] = lp
for p, lp in pages.items():
    for tag, k, ref in lp.refs:
        if ref.startswith(("http://", "https://", "tel:", "mailto:", "data:")):
            continue
        nlinks += 1
        u = urlparse(ref)
        path = unquote(u.path)
        if path == "":
            target = p
        elif path.startswith("/"):
            target = SITE / path.lstrip("/")
        else:
            target = (p.parent / path).resolve()
        if target.is_dir():
            target = target / "index.html"
        if not target.exists():
            broken += 1
            fail(f"Lien cassé dans {p.relative_to(SITE)} : {ref}")
            continue
        if u.fragment and target.suffix == ".html":
            tlp = pages.get(target)
            if tlp and u.fragment not in tlp.ids:
                broken += 1
                fail(f"Ancre introuvable dans {p.relative_to(SITE)} : {ref}")
# manifest + sitemap
man = json.loads((SITE / "manifest.json").read_text())
for ic in man["icons"]:
    if not (SITE / ic["src"].lstrip("/")).exists():
        broken += 1
        fail(f"Icône du manifest absente : {ic['src']}")
sm = (SITE / "sitemap.xml").read_text()
locs = re.findall(r"<loc>(.*?)</loc>", sm)
for loc in locs:
    if not loc.startswith("https://utile-partout.pages.dev/"):
        fail(f"Sitemap : URL hors domaine cible {loc}")
    rel = loc[len("https://utile-partout.pages.dev/"):]
    t = SITE / rel if rel else SITE / "index.html"
    if not t.exists():
        broken += 1
        fail(f"Sitemap : page absente {loc}")
notes.append(f"Liens internes vérifiés : {nlinks} ; liens cassés : {broken} ; URLs du sitemap : {len(locs)}")

# 4. contraste et tailles : mesurés sur le rendu réel (Chromium, iPhone 390 px),
# en mode normal et en Mode senior, par previews-v3/test-recherche.mjs.
css = "\n".join((SITE / f).read_text() for f in ("style.css", "recherche.css", "theme-flairat.css", "palette-claire.css") if (SITE / f).exists())
css_nc = re.sub(r"/\*.*?\*/", "", css, flags=re.S)

# 5. contenu
fiches = sorted((SITE / "fiches").glob("*.html"))
src = json.loads((ROOT / "data" / "fiches.json").read_text())
if len(fiches) != 185 or len(src["fiches"]) != 185:
    fail(f"Nombre de fiches : {len(fiches)} générées, {len(src['fiches'])} dans les données")
notes.append(f"Fiches générées : {len(fiches)}")
villes_src = sorted({f["ville"] for f in src["fiches"]})
VILLES_94 = ["Ivry-sur-Seine", "Vincennes", "Maisons-Alfort", "Alfortville", "Vitry-sur-Seine", "Villejuif",
             "Charenton-le-Pont", "Créteil", "Saint-Maur-des-Fossés", "Champigny-sur-Marne"]
GRANDES_VILLES = ["Paris 13e", "Lyon", "Marseille", "Toulouse", "Bordeaux", "Lille", "Nantes", "Nice",
                  "Strasbourg", "Montpellier", "Rennes", "Reims", "Le Havre", "Saint-Étienne"]
attendues = sorted(VILLES_94 + GRANDES_VILLES)
if villes_src != attendues:
    fail(f"Villes : {villes_src}")
_idx = (SITE / "index.html").read_text()
ordre_idx = re.findall(r'<button type="button" class="city" data-city="([^"]+)"', _idx)
idx_villes = set(ordre_idx)
# ordre d'affichage : 10 villes du Val-de-Marne puis 14 grandes villes, groupées
if ordre_idx != VILLES_94 + GRANDES_VILLES:
    fail(f"Accueil : ordre des boutons de ville {ordre_idx}")
if 'class="cities" id="liste-villes"' not in _idx or _idx.count('class="cities"') != 1:
    fail("Accueil : liste unique .cities attendue par filtre-villes.js absente ou multiple")
if 'id="filtre-ville"' in _idx:
    fail("Accueil : ancien champ #filtre-ville encore présent (doublon avec le filtre de Claude)")
for gid, membres in (("val-de-marne", VILLES_94), ("grandes-villes", GRANDES_VILLES)):
    g = re.search(rf'<h3 class="city-group city-group-title" data-group="{gid}"(.*?)(?=<h3 class="city-group|</div>)', _idx, flags=re.S)
    if not g or re.findall(r'data-city="([^"]+)"', g.group(1)) != membres:
        fail(f"Accueil : groupe de villes « {gid} » absent ou incomplet")
if not (SITE / "filtre-villes.js").exists():
    fail("filtre-villes.js absent")
if sorted(idx_villes) != attendues:
    fail(f"Accueil : boutons de ville {sorted(idx_villes)}")
notes.append(f"Villes : {len(villes_src)} ({', '.join(villes_src)})")
ids_src = [f["id"] for f in src["fiches"]]
if len(ids_src) != len(set(ids_src)):
    fail("Ids de fiches en double")

# mention de couverture : 24 villes, accueil + mentions légales
couv = "Pour l'instant, 24 villes sont couvertes en détail : 10 villes du Val-de-Marne et 14 grandes villes en France. L'extension continue, ville par ville."
for nom in ("index.html", "mentions-legales.html"):
    t = (SITE / nom).read_text()
    if couv not in t and couv.replace("'", "&#x27;") not in t:
        fail(f"{nom} : mention de couverture « 24 villes » absente")
for pg in SITE.rglob("*.html"):
    if re.search(r"(?<!\d)(4|6|12|18) villes sont couvertes", pg.read_text()):
        fail(f"{pg.relative_to(SITE)} : ancienne mention « 4 villes »")
notes.append("Mention de couverture « 24 villes » : accueil + mentions légales ; filtre rapide et 2 groupes de villes sur l'accueil")
cats = sorted((SITE / "categories").glob("*.html"))
if len(cats) != 6:
    fail(f"Pages de catégorie : {len(cats)}")
notes.append(f"Pages de catégorie : {len(cats)}")

fl = (SITE / "fiches" / "flairat-deratisation-naturelle-sans-poison.html").read_text()
if "Transparence : activité de l&#x27;éditeur d&#x27;Utile Partout." not in fl and "Transparence : activité de l'éditeur d'Utile Partout." not in fl:
    fail("Flairat : mention de transparence absente")
if "Y aller" in fl:
    fail("Flairat : bouton « Y aller » présent")
if "devis" in fl.lower() and re.search(r"<(a|button|form)[^>]*>[^<]*devis", fl, flags=re.I):
    fail("Flairat : bouton/formulaire de devis")
if not re.search(r'href="https://flairat\.fr/?"', fl):
    fail("Flairat : lien vers flairat.fr absent")
if "Pas de téléphone public" in fl:
    fail("Flairat : « Pas de téléphone public » alors que Flai a décidé d'afficher le numéro public")
if 'href="tel:0783021180"' not in fl or "07 83 02 11 80" not in fl:
    fail("Flairat : numéro public 07 83 02 11 80 absent")
notes.append("Flairat : transparence présente, numéro public 07 83 02 11 80 affiché, pas de « Y aller », pas de bouton devis")

nl = 0
for p in SITE.rglob("*.html"):
    s = p.read_text()
    # aucun lien ni bouton vers la newsletter, nulle part
    if p.name != "newsletter.html" and re.search(r"""href="[^"]*newsletter""", s, flags=re.I) or (p.name != "newsletter.html" and re.search(r"<a[^>]*>[^<]*newsletter", s, flags=re.I)):
        nl += 1
        fail(f"Lien/bouton Newsletter dans {p.relative_to(SITE)}")
    if p.name != "newsletter.html" and p.name != "mentions-legales.html" and re.search(r"newsletter", s, flags=re.I):
        nl += 1
        fail(f"Newsletter mentionnée dans {p.relative_to(SITE)}")
nws = SITE / "newsletter.html"
if nws.exists():
    s = nws.read_text()
    if "<form" in s or "<input" in s:
        fail("newsletter.html : formulaire de collecte présent")
    notes.append("newsletter.html : page de repli pour les anciens liens (sans formulaire, non liée, hors sitemap)")
notes.append(f"Boutons/onglets Newsletter : {nl}")

# Y aller : garde-fou des liens imprécis (schéma Lot 1 de Muse)
# - jamais de « Y aller » sur la fiche de l'éditeur (Flairat) ;
# - bouton « Y aller » global seulement si adresse_gps précise ;
# - fiches multi-lieux : pas de bouton global, un « Y aller : <lieu> » seulement pour un lieu avec adresse_gps précise.
from urllib.parse import quote as _quote
editeur = "flairat-deratisation-naturelle-sans-poison"
n_global, n_lieux = 0, 0
for f in src["fiches"]:
    fid = f["id"]
    s = (SITE / "fiches" / f"{fid}.html").read_text()
    cta = re.search(r'<div class="actions[^"]*">(.*?)</div>', s, flags=re.S)
    cta = cta.group(1) if cta else ""
    globaux = re.findall(r'<a class="go" href="([^"]+)"[^>]*>.*?Y aller</a>', cta)
    cartes = [c for c in re.findall(r'<article class="card fiche-card".*?</article>', "".join(
        (SITE / x).read_text() for x in ("index.html", "toutes-les-fiches.html")), flags=re.S) if f'fiches/{fid}.html"' in c]
    gps = (f.get("adresse_gps") or "").strip() if "adresse_gps" in f else None
    if fid == editeur:
        if "Y aller" in s or any("Y aller" in c for c in cartes):
            fail(f"{fid} : « Y aller » présent sur la fiche de l'éditeur")
        continue
    if "adresse_gps" in f:
        if gps:
            n_global += 1
            attendu = "https://www.google.com/maps/search/?api=1&query=" + _quote(gps)
            if len(globaux) != 1 or globaux[0].replace("&amp;", "&") != attendu:
                fail(f"{fid} : bouton « Y aller » global absent ou ne visant pas l'adresse précise")
        else:
            if globaux or "Y aller</a>" in "".join(cartes):
                fail(f"{fid} : « Y aller » global présent alors qu'aucune adresse précise n'existe")
    lieux = [l for l in (f.get("lieux") or []) if isinstance(l, dict)]
    blocs = re.findall(r"<li><strong>(.*?)</strong>(.*?)</li>", s, flags=re.S)
    for l in lieux:
        nom = l.get("nom") or "Lieu"
        bloc = next((b for n, b in blocs if _html.unescape(n) == nom), None)
        if bloc is None:
            fail(f"{fid} : lieu « {nom} » non affiché")
            continue
        lgps = (l.get("adresse_gps") or "").strip()
        a_lien = "lieu-go" in bloc
        if lgps:
            n_lieux += 1
            attendu = "https://www.google.com/maps/search/?api=1&query=" + _quote(lgps)
            hrefs = [h.replace("&amp;", "&") for h in re.findall(r'href="([^"]+)"', bloc)]
            if not a_lien or attendu not in hrefs:
                fail(f"{fid} : lieu « {nom} » sans itinéraire vers son adresse précise")
        elif a_lien:
            fail(f"{fid} : lieu « {nom} » a un itinéraire alors qu'il n'a pas d'adresse précise")
    if not lieux and "lieu-go" in s:
        fail(f"{fid} : lien de lieu inattendu")
notes.append(f"« Y aller » global vers une adresse précise : {n_global} fiches ; itinéraires par lieu précis : {n_lieux} ; Flairat sans « Y aller »")

# Lot 1 : date de vérification individuelle, téléphones, horaires, sources
dates_ko, tel_ko, hor_ko, src_ko = [], [], [], []
for f in src["fiches"]:
    s = (SITE / "fiches" / f"{f['id']}.html").read_text()
    d = f.get("date_verification") or ""
    m = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", d)
    mois = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]
    attendu = f"{int(m.group(3))} {mois[int(m.group(2)) - 1]} {m.group(1)}" if m else d
    if f"Vérifié le {attendu}." not in s:
        dates_ko.append(f["id"])
    tel = f.get("telephone_public")
    if tel:
        chiffres = re.sub(r"[^0-9+]", "", tel)
        if f'href="tel:{chiffres}"' not in s or tel not in s:
            tel_ko.append(f["id"])
    hor = f.get("horaires")
    if hor and hor != f.get("description") and hor.replace("'", "&#x27;") not in s and hor not in s:
        hor_ko.append(f["id"])
    so = f.get("source_officielle")
    if so and f'href="{so}"' not in s and f'href="{so.replace("&", "&amp;")}"' not in s:
        src_ko.append(f["id"])
for nom, lst in (("date de vérification individuelle absente", dates_ko), ("téléphone absent", tel_ko),
                 ("horaires absents", hor_ko), ("source officielle absente", src_ko)):
    if lst:
        fail(f"Lot 1 : {nom} : {lst}")
nb_tel = sum(1 for f in src["fiches"] if f.get("telephone_public"))
notes.append(f"Lot 1 : {len(src['fiches']) - len(dates_ko)}/{len(src['fiches'])} fiches avec leur date individuelle ; "
             f"{nb_tel} fiches avec téléphone affiché ; horaires affichés ; sources officielles liées")

# Astuces du Lot 1 + glossaire
ast = json.loads((ROOT / "data" / "astuces.json").read_text())
for a in ast["astuces"]:
    pa = SITE / "astuces" / f"{a['id']}.html"
    if not pa.exists():
        fail(f"Astuce absente : {a['id']}")
        continue
    s = pa.read_text()
    if a["id"].startswith("sms") and "nuisibles" in s:
        fail("Astuce SMS : image « nuisibles » utilisée")
    if "sms" in a["id"] and "astuce-sms-arnaque.svg" not in s:
        fail("Astuce SMS : image dédiée absente")
if len(ast["astuces"]) != 7:
    fail(f"Nombre d'astuces : {len(ast['astuces'])}")
for a in ast["astuces"]:
    pa = SITE / "astuces" / f"{a['id']}.html"
    if pa.exists():
        imgs = re.findall(r'src="[^"]*img/([^"]+)"', pa.read_text())
        if any("nuisibles" in i for i in imgs):
            fail(f"Astuce {a['id']} : image « nuisibles » utilisée")
        if a["id"] in ("verifier-numero-avant-rappeler", "reconnaitre-vrai-courrier-officiel"):
            dediee = {"verifier-numero-avant-rappeler": "astuce-verifier-numero.svg", "reconnaitre-vrai-courrier-officiel": "astuce-courrier-officiel.svg"}[a["id"]]
            if dediee not in imgs or not (SITE / "img" / dediee).exists():
                fail(f"Astuce {a['id']} : illustration dédiée absente")
notes.append(f"Astuces générées : {sum(1 for a in ast['astuces'] if (SITE / 'astuces' / (a['id'] + '.html')).exists())}/{len(ast['astuces'])}")
gl = ROOT / "data" / "glossaire.json"
if gl.exists():
    termes = json.loads(gl.read_text())["termes"]
    tout = "".join(p.read_text() for p in (SITE / "fiches").glob("*.html"))
    absents = [t["terme"] for t in termes if _html.escape(t["explication"], quote=True) not in tout]
    if absents:
        fail(f"Glossaire : explication non affichée pour {absents}")
    notes.append(f"Glossaire : {len(termes) - len(absents)}/{len(termes)} explications affichées sur les fiches concernées")

# fiches sans téléphone
nophone = [f["id"] for f in src["fiches"] if not f.get("telephone_public")]
for fid in nophone:
    s = (SITE / "fiches" / f"{fid}.html").read_text()
    if "Pas de téléphone public" not in s:
        fail(f"{fid} : mention « Pas de téléphone public » absente")
notes.append(f"Fiches sans téléphone avec la mention « Pas de téléphone public » : {len(nophone)}")

# boutons « Appeler / Y aller » des fiches : dans le flux de la carte, jamais flottants
if re.search(r"\.cta\{[^}]*position:\s*(fixed|sticky)", css_nc):
    fail("CSS : les boutons « Appeler / Y aller » de la fiche sont encore flottants")
if "has-cta" in css_nc or any("has-cta" in pg.read_text() for pg in SITE.rglob("*.html")):
    fail("Classe has-cta (réserve pour boutons flottants) encore présente")
pos_ko = []
for f in src["fiches"]:
    s = (SITE / "fiches" / f"{f['id']}.html").read_text()
    m = re.search(r'<article class="panel[^"]*">(.*?)</article>', s, flags=re.S)
    art = m.group(1) if m else ""
    i_cta, i_h2, i_lead = art.find('class="actions'), art.find("<h2>"), art.find('class="lead"')
    if i_cta < 0 or not (i_h2 < i_cta < i_lead) or s.count('class="actions') != 1:
        pos_ko.append(f["id"])
    if not f.get("telephone_public") and "Pas de téléphone public" not in art[i_cta:i_lead]:
        pos_ko.append(f["id"] + " (mention sans téléphone)")
if pos_ko:
    fail(f"Boutons de fiche mal placés : {pos_ko}")
notes.append(f"Boutons « Appeler / Y aller » dans le flux de la carte, sous le titre : {len(src['fiches']) - len(pos_ko)}/{len(src['fiches'])} fiches ; aucun bouton flottant")

# bouton retour
for p in list((SITE / "fiches").glob("*.html")) + cats + list((SITE / "astuces").glob("*.html")) + [SITE / "mentions-legales.html"]:
    if 'class="retour"' not in p.read_text():
        fail(f"Bouton Retour absent : {p.relative_to(SITE)}")

# accueil : résultats masqués à l'arrivée
idx = (SITE / "index.html").read_text().replace("&#8209;", "-")
if '<div id="resultats" hidden>' not in idx:
    fail("Accueil : la liste des fiches n'est pas masquée à l'arrivée")
for t in ("Dans quelle ville êtes-vous ?", "Que cherchez-vous ?", "Appelez ou allez-y", 
          "Les services utiles près de chez vous, partout en France.", "L'extension continue, ville par ville."):
    if t not in idx and t.replace("'", "&#x27;") not in idx:
        fail(f"Accueil : texte attendu absent : {t}")

# tailles de police < 18px
small = []
for m in re.finditer(r"font-size\s*:\s*(\d+(?:\.\d+)?)px", css_nc):
    if float(m.group(1)) < 18:
        small.append(m.group(0))
for p in SITE.rglob("*.html"):
    for m in re.finditer(r"font-size\s*:\s*(\d+(?:\.\d+)?)px", p.read_text()):
        if float(m.group(1)) < 18:
            small.append(f"{p.name}: {m.group(0)}")
if small:
    fail(f"Tailles de texte < 18 px : {small}")
notes.append(f"Déclarations font-size < 18 px : {len(small)}")

# vouvoiement résiduel
tu = []
for p in SITE.rglob("*.html"):
    txt = re.sub(r"<[^>]+>", " ", p.read_text())
    for m in re.finditer(r"\b(tu|toi|ton|ta|tes|chez toi)\b", txt, flags=re.I):
        tu.append(f"{p.name}: {m.group(0)}")
if tu:
    fail(f"Tutoiement résiduel : {tu}")
notes.append(f"Tutoiement résiduel : {len(tu)}")

# fichiers attendus
for f in ("404.html", "robots.txt", "sitemap.xml", "manifest.json", "img/favicon.svg", "img/apple-touch-icon.png", "mentions-legales.html"):
    if not (SITE / f).exists():
        fail(f"Fichier attendu absent : {f}")


# 6. Chantier 1 : thème, Mode senior, filtre, notes de divergence, recherche globale
html_pages = sorted(SITE.rglob("*.html"))
ko = []
for pg in html_pages:
    t = pg.read_text()
    if '<html lang="fr">' not in t:
        ko.append(f"{pg.relative_to(SITE)} : <html lang=fr absent")
    if pg.name in ("anti-arnaque-sms.html", "courses-moins-cheres.html", "whatsapp-gros-caracteres.html"):
        continue
    head = t.split("</head>")[0]
    links = re.findall(r'<link rel="stylesheet" href="([^"]+)"', head)
    if not links or not links[-1].endswith("palette-claire.css"):
        ko.append(f"{pg.relative_to(SITE)} : palette-claire.css pas en dernier ({links})")
    if not any(l.endswith("theme-flairat.css") for l in links):
        ko.append(f"{pg.relative_to(SITE)} : theme-flairat.css absent")
    if not re.search(r'<script src="[^"]*mode-senior\.js"></script>', head):
        ko.append(f"{pg.relative_to(SITE)} : mode-senior.js absent ou avec defer")
    if pg.name != "404.html" or True:
        if 'theme-flairat.css' in head and not re.search(r'<script src="[^"]*filtre-villes\.js" defer></script>', head) and "refresh" not in head:
            ko.append(f"{pg.relative_to(SITE)} : filtre-villes.js absent ou sans defer")
    if "refresh" not in head and "data-recherche-ouvrir" not in t:
        ko.append(f"{pg.relative_to(SITE)} : bouton Recherche absent de l'en-tête")
for x in ko:
    fail(x)
notes.append(f"Chantier 1 : <html lang=fr, theme-flairat.css puis palette-claire.css en dernier, mode-senior.js sans defer, filtre-villes.js avec defer, bouton Recherche dans l'en-tête : {len(html_pages)} pages, {len(ko)} écart(s)")

# ancien CSS : seulement des règles d'affichage / masquage
props_ok = {"display", "position", "left", "top"}
vis = []
for m in re.finditer(r"([^{}]+)\{([^{}]*)\}", re.sub(r"/\*.*?\*/", "", (SITE / "style.css").read_text(), flags=re.S)):
    for d in m.group(2).split(";"):
        if ":" in d and d.split(":", 1)[0].strip() not in props_ok:
            vis.append(m.group(1).strip() + " {" + d.strip() + "}")
if vis:
    fail(f"style.css : règles visuelles restantes {vis}")
notes.append(f"style.css : uniquement des règles d'affichage/masquage ({len(vis)} règle visuelle)")

# notes de divergence
src_f = json.loads((ROOT / "data" / "fiches.json").read_text())["fiches"]
attendues_div = [f["id"] for f in src_f if re.search(r"diverg|contradic", f.get("note_verification") or "", re.I)]
manquantes = [i for i in attendues_div if 'class="fiche-divergence-note"' not in (SITE / "fiches" / f"{i}.html").read_text()]
en_trop = [p.stem for p in (SITE / "fiches").glob("*.html") if 'class="fiche-divergence-note"' in p.read_text() and p.stem not in attendues_div]
if manquantes or en_trop:
    fail(f"Notes de divergence : manquantes {manquantes}, en trop {en_trop}")
if any(re.search(r"null|adresse_gps", p.read_text()) for p in (SITE / "fiches").glob("*.html")):
    fail("Mention technique « null » ou « adresse_gps » visible sur une fiche")
notes.append(f"Notes de divergence affichées (.fiche-divergence-note) : {len(attendues_div) - len(manquantes)}/{len(attendues_div)} fiches concernées")

# recherche globale
idx_path = SITE / "recherche-index.json"
if not idx_path.exists():
    fail("recherche-index.json absent")
else:
    idx = json.loads(idx_path.read_text())
    cnt = {k: sum(1 for x in idx if x["k"] == k) for k in ("ville", "service", "fiche", "astuce")}
    if cnt["ville"] != 24 or cnt["fiche"] != 185 or cnt["astuce"] != 7 or cnt["service"] != 6:
        fail(f"Index de recherche incomplet : {cnt}")
    for x in idx:
        u = x["u"].split("?")[0]
        if not (SITE / u).exists():
            fail(f"Index de recherche : cible absente {x['u']}")
    notes.append(f"Recherche globale : index {cnt}, {(idx_path.stat().st_size + 1023) // 1024} Ko")
for f in ("recherche.css", "palette-claire.css", "recherche-globale.js", "mode-senior.js", "filtre-villes.js", "theme-flairat.css"):
    if not (SITE / f).exists():
        fail(f"Fichier absent : {f}")

print()
for n in notes:
    print("•", n)
if errors:
    print(f"\nÉCHEC : {len(errors)} problème(s)")
    for x in errors:
        print("  -", x)
    sys.exit(1)
print("\nTOUS LES CONTRÔLES SONT OK")
