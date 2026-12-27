/*!
 * filtre-villes.js — Utile Partout
 *
 * Filtre rapide au-dessus de la liste des villes (.cities contenant des .city).
 *  - On tape quelques lettres : seules les villes qui correspondent restent.
 *  - Sans accents ni majuscules à respecter : « creteil » trouve « Créteil »,
 *    « st maur » trouve « Saint-Maur-des-Fossés », « 13 » trouve « Paris 13e ».
 *  - Une seule ville restante + touche Entrée du clavier : elle est choisie.
 *  - Sur iPhone, la liste montre trois lignes (la ville en cours en premier)
 *    et un bouton « Voir les 24 villes ».
 *  - Zéro collecte : rien n'est gardé, rien n'est envoyé.
 *
 * Branchement, dans <head> avec defer ou juste avant </body> :
 *     <script src="filtre-villes.js" defer></script>
 *
 * Le filtre ne s'affiche qu'à partir de 9 villes. Pour changer ce seuil :
 *     <div class="cities" data-filtre-min="5">
 * Si la liste des villes est dessinée après coup par un autre script,
 * appeler ensuite :  FiltreVilles.rafraichir();
 */
(function (win, doc) {
  'use strict';

  var MIN_VILLES = 9;
  var TEXTES = {
    label: 'Chercher une ville',
    effacer: 'Effacer',
    effacerAria: 'Effacer la recherche de ville',
    toutes: function (n) { return 'Voir les ' + n + ' villes'; },
    moins: 'Voir moins de villes',
    une: '1 ville trouvée.',
    plusieurs: function (n) { return n + ' villes trouvées.'; },
    aucune: function (q) {
      return 'Aucune ville trouvée pour « ' + q + ' ». Elle n\u2019est peut-être pas encore ' +
        'dans l\u2019annuaire. Vérifiez aussi l\u2019orthographe.';
    }
  };
  var compteur = 0;
  var filtres = [];

  /* « Saint-Maur-des-Fossés » -> « saint maur des fosses » */
  function normaliser(texte) {
    var s = String(texte || '');
    if (s.normalize) { s = s.normalize('NFD').replace(/[\u0300-\u036f]/g, ''); }
    return s.toLowerCase()
      .replace(/\u0153/g, 'oe').replace(/\u00e6/g, 'ae')
      .replace(/[^a-z0-9]+/g, ' ')
      .replace(/\bste\b/g, 'sainte').replace(/\bst\b/g, 'saint')
      .replace(/^ +| +$/g, '');
  }

  /* Chaque mot tapé doit commencer un mot du nom de la ville */
  function correspond(nom, requete) {
    if (!requete) { return true; }
    /* « paris13 » tapé sans espace trouve « Paris 13e » */
    if (nom.replace(/ /g, '').indexOf(requete.replace(/ /g, '')) === 0) { return true; }
    var mots = nom.split(' ');
    var jetons = requete.split(' ');
    for (var i = 0; i < jetons.length; i++) {
      var trouve = false;
      for (var j = 0; j < mots.length; j++) {
        if (mots[j].indexOf(jetons[i]) === 0) { trouve = true; break; }
      }
      if (!trouve) { return false; }
    }
    return true;
  }

  function creer(balise, classe, texte) {
    var el = doc.createElement(balise);
    if (classe) { el.className = classe; }
    if (texte) { el.textContent = texte; }
    return el;
  }

  function basculerClasse(el, classe, oui) {
    if (el.classList.contains(classe) !== oui) { el.classList[oui ? 'add' : 'remove'](classe); }
  }

  function installer(liste) {
    if (liste.getAttribute('data-filtre-pret') === '1') { return true; }
    if (liste.tagName === 'SELECT' || liste.querySelector('select')) { return false; }
    var seuil = parseInt(liste.getAttribute('data-filtre-min'), 10) || MIN_VILLES;
    if (liste.querySelectorAll('.city').length < seuil) { return false; }
    liste.setAttribute('data-filtre-pret', '1');

    var numero = ++compteur;
    if (!liste.id) { liste.id = 'liste-villes-' + numero; }

    /* Le champ de recherche, posé juste au-dessus de la liste */
    var bloc = creer('div', 'cities-filter');
    var label = creer('label', 'cities-filter-label', TEXTES.label);
    label.setAttribute('for', 'filtre-ville-' + numero);
    var rangee = creer('div', 'cities-filter-field');
    var champ = creer('input', 'cities-filter-input');
    champ.id = 'filtre-ville-' + numero;
    champ.type = 'search';
    champ.placeholder = TEXTES.label;
    champ.setAttribute('autocomplete', 'off');
    champ.setAttribute('autocorrect', 'off');
    champ.setAttribute('autocapitalize', 'off');
    champ.setAttribute('spellcheck', 'false');
    champ.setAttribute('enterkeyhint', 'search');
    champ.setAttribute('aria-controls', liste.id);
    var effacer = creer('button', 'cities-filter-clear', TEXTES.effacer);
    effacer.type = 'button';
    effacer.hidden = true;
    effacer.setAttribute('aria-label', TEXTES.effacerAria);
    var statut = creer('p', 'cities-filter-status');
    statut.setAttribute('role', 'status');
    statut.setAttribute('aria-live', 'polite');
    rangee.appendChild(champ);
    rangee.appendChild(effacer);
    bloc.appendChild(label);
    bloc.appendChild(rangee);
    bloc.appendChild(statut);
    liste.parentNode.insertBefore(bloc, liste);

    /* Le bouton « Voir les 24 villes », posé juste sous la liste */
    var plus = creer('button', 'cities-more');
    plus.type = 'button';
    plus.hidden = true;
    plus.setAttribute('aria-controls', liste.id);
    liste.parentNode.insertBefore(plus, liste.nextSibling);
    liste.classList.add('cities-repliable');

    var seule = null;     /* la ville unique qui reste, s'il n'y en a qu'une */
    var enAttente = false;

    /* l'enfant direct de la liste qui contient cette ville (<li> ou la ville) */
    function boite(ville) {
      var n = ville;
      while (n.parentNode && n.parentNode !== liste) { n = n.parentNode; }
      return n;
    }

    function majPlus() {
      var ouvert = liste.classList.contains('cities-ouvertes');
      var texte = ouvert ? TEXTES.moins : TEXTES.toutes(liste.querySelectorAll('.city').length);
      if (plus.textContent !== texte) { plus.textContent = texte; }
      plus.setAttribute('aria-expanded', ouvert ? 'true' : 'false');
      /* utile seulement si la liste repliée cache des villes */
      var cache = ouvert || liste.scrollHeight > liste.clientHeight + 4;
      plus.hidden = champ.value !== '' || !cache;
    }

    function ouvrir(oui) {
      basculerClasse(liste, 'cities-ouvertes', oui);
      if (!oui) { liste.scrollTop = 0; }
      majPlus();
    }

    function filtrer() {
      var brut = champ.value.replace(/^\s+|\s+$/g, '');
      var requete = normaliser(brut);
      var villes = liste.querySelectorAll('.city');
      var visibles = 0;
      var premiere = null;
      for (var i = 0; i < villes.length; i++) {
        var ok = correspond(normaliser(villes[i].textContent), requete);
        var b = boite(villes[i]);
        if (b.hidden === ok) { b.hidden = !ok; }
        if (ok) { visibles++; if (!premiere) { premiere = villes[i]; } }
      }
      var actif = requete !== '';
      basculerClasse(liste, 'filtre-actif', actif);
      effacer.hidden = champ.value === '';
      seule = actif && visibles === 1 ? premiere : null;
      var message = '';
      if (actif) {
        message = visibles === 0 ? TEXTES.aucune(brut)
          : visibles === 1 ? TEXTES.une : TEXTES.plusieurs(visibles);
      }
      if (statut.textContent !== message) { statut.textContent = message; }
      majPlus();
    }

    function vider() {
      if (champ.value !== '') { champ.value = ''; }
      filtrer();
    }

    function plusTard() {
      if (enAttente) { return; }
      enAttente = true;
      win.setTimeout(function () { enAttente = false; filtrer(); }, 30);
    }

    champ.addEventListener('input', filtrer);
    champ.addEventListener('keydown', function (e) {
      var touche = e.key || '';
      if (touche === 'Enter') {
        e.preventDefault();
        if (seule) { seule.click(); }
        champ.blur();
      } else if (touche === 'Escape' || touche === 'Esc') {
        vider();
      }
    });
    effacer.addEventListener('click', function () {
      vider();
      champ.focus();
    });
    plus.addEventListener('click', function () {
      ouvrir(!liste.classList.contains('cities-ouvertes'));
    });

    /* Une ville vient d'être choisie : on referme le clavier, on réaffiche
       tout et on replie (la ville choisie passe en premier). */
    liste.addEventListener('click', function (e) {
      var cible = e.target;
      while (cible && cible !== liste && !(cible.classList && cible.classList.contains('city'))) {
        cible = cible.parentNode;
      }
      if (!cible || cible === liste) { return; }
      champ.blur();
      win.setTimeout(function () { vider(); ouvrir(false); }, 0);
    });

    /* Au clavier : si le curseur arrive sur une ville cachée, on déplie */
    liste.addEventListener('focusin', function (e) {
      if (liste.classList.contains('cities-ouvertes')) { return; }
      var cible = e.target;
      if (!cible || !cible.getBoundingClientRect) { return; }
      var bas = liste.getBoundingClientRect().top + liste.clientHeight;
      if (cible.getBoundingClientRect().bottom > bas + 1 || liste.scrollTop > 0) {
        liste.scrollTop = 0;
        ouvrir(true);
      }
    });

    /* La liste est redessinée ou la ville en cours change : on suit */
    if (win.MutationObserver) {
      new win.MutationObserver(plusTard).observe(liste, {
        childList: true,
        subtree: true,
        attributes: true,
        attributeFilter: ['class', 'aria-pressed', 'aria-current', 'aria-selected']
      });
    }
    win.addEventListener('resize', majPlus);
    win.addEventListener('load', majPlus);
    doc.addEventListener('modesenior', majPlus);

    filtres.push({ filtrer: filtrer });
    filtrer();
    return true;
  }

  function rafraichir() {
    var listes = doc.querySelectorAll('.cities');
    var pret = 0;
    for (var i = 0; i < listes.length; i++) {
      if (installer(listes[i])) { pret++; }
    }
    for (var j = 0; j < filtres.length; j++) { filtres[j].filtrer(); }
    return pret;
  }

  function demarrer() {
    if (rafraichir() > 0 || !win.MutationObserver) { return; }
    /* Les villes arrivent peut-être plus tard : on guette 15 secondes au plus */
    var prevu = false;
    var obs = new win.MutationObserver(function () {
      if (prevu) { return; }
      prevu = true;
      win.setTimeout(function () {
        prevu = false;
        if (rafraichir() > 0) { obs.disconnect(); }
      }, 60);
    });
    obs.observe(doc.documentElement, { childList: true, subtree: true });
    win.setTimeout(function () { obs.disconnect(); }, 15000);
  }

  if (doc.readyState === 'loading') {
    doc.addEventListener('DOMContentLoaded', demarrer);
  } else {
    demarrer();
  }

  win.FiltreVilles = { rafraichir: rafraichir };
})(window, document);
