/*!
 * mode-senior.js — Utile Partout
 *
 * Bouton « Mode senior » : texte plus gros, écran clair, gros boutons.
 *  - Ajoute ou retire la classe "mode-senior" sur <html> et sur <body>.
 *  - Garde le choix dans localStorage, sur l'appareil uniquement.
 *  - Zéro collecte : aucun envoi réseau, aucun cookie, aucun traceur.
 *
 * Branchement : dans <head>, SANS defer ni async, après theme-flairat.css :
 *     <script src="mode-senior.js"></script>
 * Chargé ainsi, le bon thème s'affiche dès le premier écran (pas de flash).
 *
 * Le bouton est créé tout seul, en haut de la page. Pour le placer ailleurs,
 * mettre dans le HTML un bouton portant l'attribut data-mode-senior :
 *     <button type="button" data-mode-senior>Mode senior</button>
 */
(function (win, doc) {
  'use strict';

  var CLE = 'utile-partout.mode-senior';
  var CLASSE = 'mode-senior';
  var COULEUR_BARRE = { normal: '#fffaf5', senior: '#fffaf5' };
  var TEXTES = {
    activer: 'Mode senior : texte plus gros',
    quitter: 'Quitter le mode senior',
    annonceOn: 'Mode senior activé. Le texte et les boutons sont plus gros.',
    annonceOff: 'Mode senior désactivé. Retour à l\u2019affichage normal.'
  };
  var ICONE = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" ' +
    'stroke-linecap="round" aria-hidden="true" focusable="false">' +
    '<circle cx="10.5" cy="10.5" r="6.5"/><path d="M15.5 15.5L21 21M10.5 7.8v5.4M7.8 10.5h5.4"/></svg>';

  var racine = doc.documentElement;
  var enMemoire = false; /* secours si le stockage est bloqué (navigation privée) */
  var stockageOk = true;
  var boutons = [];
  var annonce = null;

  function lire() {
    if (stockageOk) {
      try { return win.localStorage.getItem(CLE) === '1'; }
      catch (e) { stockageOk = false; }
    }
    return enMemoire;
  }

  function ecrire(actif) {
    enMemoire = actif;
    try {
      if (actif) { win.localStorage.setItem(CLE, '1'); }
      else { win.localStorage.removeItem(CLE); }
    } catch (e) { stockageOk = false; /* le choix vaudra pour cette page seulement */ }
  }

  function estActif() {
    return racine.classList.contains(CLASSE);
  }

  /* Couleur de la barre de Safari (haut de l'écran sur iPhone) */
  function majCouleurBarre(actif) {
    if (!doc.head) { return; }
    var meta = doc.querySelector('meta[name="theme-color"]:not([media])');
    if (!meta) {
      meta = doc.createElement('meta');
      meta.setAttribute('name', 'theme-color');
      doc.head.appendChild(meta);
    }
    meta.setAttribute('content', actif ? COULEUR_BARRE.senior : COULEUR_BARRE.normal);
  }

  /* Hauteur réelle de la barre du bas : la page garde la place qu'il faut */
  function mesurerNav() {
    var nav = doc.querySelector('.bottomnav');
    if (!nav) { racine.style.removeProperty('--nav-h'); return; }
    var h = nav.getBoundingClientRect().height;
    if (h > 0) { racine.style.setProperty('--nav-h', Math.ceil(h) + 'px'); }
  }

  function majBoutons(actif) {
    for (var i = 0; i < boutons.length; i++) {
      var b = boutons[i];
      var texte = b.querySelector('.senior-toggle-txt');
      if (texte) {
        texte.textContent = actif ? TEXTES.quitter : TEXTES.activer;
      } else {
        /* bouton fourni par le site : son texte ne change pas, on dit son état */
        b.setAttribute('aria-pressed', actif ? 'true' : 'false');
      }
    }
  }

  function appliquer(actif, annoncer) {
    racine.classList[actif ? 'add' : 'remove'](CLASSE);
    if (doc.body) { doc.body.classList[actif ? 'add' : 'remove'](CLASSE); }
    majBoutons(actif);
    majCouleurBarre(actif);
    mesurerNav();
    if (annoncer && annonce) {
      annonce.textContent = actif ? TEXTES.annonceOn : TEXTES.annonceOff;
    }
    try {
      doc.dispatchEvent(new win.CustomEvent('modesenior', { detail: { actif: actif } }));
    } catch (e) { /* très vieux navigateur : pas d'événement, rien de grave */ }
  }

  function basculer() {
    var actif = !estActif();
    ecrire(actif);
    appliquer(actif, true);
    return actif;
  }

  function creerBouton() {
    var barre = doc.createElement('div');
    barre.className = 'senior-bar';
    var b = doc.createElement('button');
    b.type = 'button';
    b.className = 'senior-toggle';
    b.setAttribute('data-mode-senior', '');
    b.innerHTML = ICONE + '<span class="senior-toggle-txt"></span>';
    barre.appendChild(b);
    doc.body.insertBefore(barre, doc.body.firstChild);
    return b;
  }

  function creerAnnonce() {
    var p = doc.createElement('p');
    p.className = 'senior-annonce';
    p.setAttribute('role', 'status');
    p.setAttribute('aria-live', 'polite');
    /* invisible à l'écran même sans la feuille de style, lu par VoiceOver */
    p.style.position = 'absolute';
    p.style.width = '1px';
    p.style.height = '1px';
    p.style.overflow = 'hidden';
    p.style.clip = 'rect(0 0 0 0)';
    p.style.whiteSpace = 'nowrap';
    doc.body.appendChild(p);
    return p;
  }

  function demarrer() {
    var fournis = doc.querySelectorAll('[data-mode-senior]');
    boutons = [];
    for (var i = 0; i < fournis.length; i++) { boutons.push(fournis[i]); }
    if (!boutons.length) { boutons.push(creerBouton()); }
    for (var j = 0; j < boutons.length; j++) {
      boutons[j].addEventListener('click', basculer);
    }
    annonce = creerAnnonce();
    appliquer(lire(), false);
  }

  /* 1. Tout de suite : la classe sur <html>, avant le premier affichage */
  if (lire()) { racine.classList.add(CLASSE); }

  /* 2. Dès que <body> existe : la même classe sur <body> */
  (function quandCorpsPret() {
    function poser() { if (lire()) { doc.body.classList.add(CLASSE); } }
    if (doc.body) { poser(); return; }
    if (win.MutationObserver) {
      var obs = new win.MutationObserver(function () {
        if (doc.body) { obs.disconnect(); poser(); }
      });
      obs.observe(racine, { childList: true });
    }
  })();

  /* 3. Page prête : le bouton */
  if (doc.readyState === 'loading') {
    doc.addEventListener('DOMContentLoaded', demarrer);
  } else {
    demarrer();
  }

  /* Même choix dans tous les onglets, et au retour arrière de Safari */
  win.addEventListener('storage', function (e) {
    if (e.key === CLE || e.key === null) { appliquer(lire(), false); }
  });
  win.addEventListener('pageshow', function (e) {
    if (e.persisted) { appliquer(lire(), false); }
  });
  win.addEventListener('resize', mesurerNav);
  win.addEventListener('load', mesurerNav);

  /* Petite porte d'entrée pour le reste du site et pour les tests */
  win.ModeSenior = {
    estActif: estActif,
    basculer: basculer,
    activer: function () { ecrire(true); appliquer(true, true); },
    desactiver: function () { ecrire(false); appliquer(false, true); },
    remesurer: mesurerNav
  };
})(window, document);
