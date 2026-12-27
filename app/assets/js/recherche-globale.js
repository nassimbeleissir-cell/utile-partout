/*!
 * recherche-globale.js — Utile Partout
 * Bouton « Recherche » dans l'en-tête de chaque page. Ouvre une recherche
 * instantanée dans tout le site (villes, services, fiches, astuces) à partir
 * de l'index statique recherche-index.json. Propositions en direct dès les
 * premières lettres, 7 au maximum. Rien n'est envoyé ni conservé.
 */
(function (doc, win) {
  'use strict';
  var MAX = 7;
  var script = doc.currentScript || doc.querySelector('script[src*="recherche-globale.js"]');
  var racine = script ? script.src.replace(/recherche-globale\.js.*$/, '') : '';
  var LIB = { ville: 'Ville', service: 'Service', fiche: 'Fiche', astuce: 'Astuce' };
  var index = null, chargement = null;
  var panneau = null, champ = null, liste = null, etat = null, dernierFocus = null, actif = -1;

  function norm(s) {
    s = String(s || '');
    if (s.normalize) { s = s.normalize('NFD').replace(/[\u0300-\u036f]/g, ''); }
    return s.toLowerCase().replace(/\u0153/g, 'oe').replace(/[^a-z0-9]+/g, ' ')
      .replace(/\bste\b/g, 'sainte').replace(/\bst\b/g, 'saint').trim();
  }

  function charger() {
    if (index) { return Promise.resolve(index); }
    if (!chargement) {
      chargement = fetch(racine + 'recherche-index.json').then(function (r) { return r.json(); })
        .then(function (d) {
          index = d.map(function (x) {
            x._t = norm(x.t);
            x._q = norm(x.t + ' ' + (x.d || '') + ' ' + (x.q || ''));
            x._m = x._q.split(' ');
            return x;
          });
          return index;
        });
    }
    return chargement;
  }

  function correspond(x, mots) {
    for (var i = 0; i < mots.length; i++) {
      var ok = false;
      for (var j = 0; j < x._m.length; j++) {
        if (x._m[j].indexOf(mots[i]) === 0) { ok = true; break; }
      }
      if (!ok && x._q.replace(/ /g, '').indexOf(mots[i]) !== 0) { return false; }
    }
    return true;
  }

  var ORDRE = { ville: 0, service: 1, fiche: 2, astuce: 3 };

  function chercher(q) {
    var nq = norm(q);
    if (!nq) { return []; }
    var mots = nq.split(' ');
    var res = [];
    for (var i = 0; i < index.length; i++) {
      var x = index[i];
      if (!correspond(x, mots)) { continue; }
      var score = x._t.indexOf(nq) === 0 ? 0 : (x._t.indexOf(nq) !== -1 ? 1 : 2);
      res.push({ x: x, s: score });
    }
    res.sort(function (a, b) {
      if (a.s !== b.s) { return a.s - b.s; }
      if (ORDRE[a.x.k] !== ORDRE[b.x.k]) { return ORDRE[a.x.k] - ORDRE[b.x.k]; }
      return a.x.t.localeCompare(b.x.t, 'fr');
    });
    // garder de la place pour chaque type quand il y a beaucoup de fiches
    var tete = [], reste = [], compte = {};
    res.forEach(function (r) {
      var k = r.x.k;
      compte[k] = (compte[k] || 0) + 1;
      var plafond = (k === 'fiche') ? 4 : 2;
      if (compte[k] <= plafond && tete.length < MAX) { tete.push(r.x); } else { reste.push(r.x); }
    });
    while (tete.length < MAX && reste.length) { tete.push(reste.shift()); }
    return tete;
  }

  function creer(tag, cls, txt) {
    var el = doc.createElement(tag);
    if (cls) { el.className = cls; }
    if (txt) { el.textContent = txt; }
    return el;
  }

  function construire() {
    panneau = creer('div', 'rg-panneau');
    panneau.id = 'recherche-globale';
    panneau.hidden = true;
    panneau.setAttribute('role', 'dialog');
    panneau.setAttribute('aria-modal', 'true');
    panneau.setAttribute('aria-label', 'Recherche dans tout le site');
    var boite = creer('div', 'rg-boite');
    var haut = creer('div', 'rg-haut');
    var label = creer('label', 'rg-label', 'Rechercher une ville, un service, une fiche ou une astuce');
    label.setAttribute('for', 'rg-champ');
    champ = creer('input', 'rg-champ');
    champ.id = 'rg-champ';
    champ.type = 'search';
    champ.placeholder = 'Ville, service, fiche…';
    champ.setAttribute('autocomplete', 'off');
    champ.setAttribute('autocorrect', 'off');
    champ.setAttribute('autocapitalize', 'off');
    champ.setAttribute('spellcheck', 'false');
    champ.setAttribute('enterkeyhint', 'search');
    champ.setAttribute('role', 'combobox');
    champ.setAttribute('aria-expanded', 'true');
    champ.setAttribute('aria-controls', 'rg-liste');
    champ.setAttribute('aria-autocomplete', 'list');
    var fermer = creer('button', 'rg-fermer', 'Fermer');
    fermer.type = 'button';
    haut.appendChild(champ);
    haut.appendChild(fermer);
    etat = creer('p', 'rg-etat');
    etat.setAttribute('role', 'status');
    etat.setAttribute('aria-live', 'polite');
    liste = creer('ul', 'rg-liste');
    liste.id = 'rg-liste';
    liste.setAttribute('role', 'listbox');
    liste.setAttribute('aria-label', 'Propositions');
    boite.appendChild(label);
    boite.appendChild(haut);
    boite.appendChild(etat);
    boite.appendChild(liste);
    panneau.appendChild(boite);
    doc.body.appendChild(panneau);

    fermer.addEventListener('click', fermerPanneau);
    panneau.addEventListener('click', function (e) { if (e.target === panneau) { fermerPanneau(); } });
    champ.addEventListener('input', afficher);
    champ.addEventListener('keydown', function (e) {
      var liens = liste.querySelectorAll('a');
      if (e.key === 'Escape') { e.preventDefault(); fermerPanneau(); }
      else if (e.key === 'ArrowDown' && liens.length) { e.preventDefault(); actif = Math.min(actif + 1, liens.length - 1); liens[actif].focus(); }
      else if (e.key === 'Enter' && liens.length) { e.preventDefault(); liens[0].click(); }
    });
    liste.addEventListener('keydown', function (e) {
      var liens = liste.querySelectorAll('a');
      var i = Array.prototype.indexOf.call(liens, doc.activeElement);
      if (e.key === 'Escape') { e.preventDefault(); fermerPanneau(); }
      else if (e.key === 'ArrowDown') { e.preventDefault(); if (i < liens.length - 1) { liens[i + 1].focus(); } }
      else if (e.key === 'ArrowUp') { e.preventDefault(); if (i > 0) { liens[i - 1].focus(); } else { champ.focus(); } }
    });
    doc.addEventListener('keydown', function (e) {
      if (e.key === 'Escape' && panneau && !panneau.hidden) { fermerPanneau(); }
    });
  }

  function afficher() {
    actif = -1;
    liste.textContent = '';
    var q = champ.value.trim();
    if (!q) { etat.textContent = 'Tapez les premières lettres : les propositions apparaissent ici.'; return; }
    if (!index) { etat.textContent = 'Chargement…'; return; }
    var res = chercher(q);
    if (!res.length) {
      etat.textContent = 'Aucune proposition pour « ' + q + ' ». Essayez un autre mot.';
      return;
    }
    etat.textContent = res.length > 1 ? res.length + ' propositions' : '1 proposition';
    res.forEach(function (x) {
      var li = creer('li', 'rg-item');
      li.setAttribute('role', 'option');
      var a = creer('a', 'rg-lien');
      a.href = racine + x.u;
      a.appendChild(creer('span', 'rg-badge rg-' + x.k, LIB[x.k]));
      var txt = creer('span', 'rg-txt');
      txt.appendChild(creer('span', 'rg-titre', x.t));
      if (x.d) { txt.appendChild(creer('span', 'rg-detail', x.d)); }
      a.appendChild(txt);
      li.appendChild(a);
      liste.appendChild(li);
    });
  }

  function ouvrir() {
    if (!panneau) { construire(); }
    dernierFocus = doc.activeElement;
    panneau.hidden = false;
    doc.documentElement.classList.add('rg-ouvert');
    champ.value = '';
    afficher();
    charger().then(afficher, function () { etat.textContent = 'La recherche n\u2019est pas disponible pour le moment.'; });
    setTimeout(function () { champ.focus(); }, 30);
  }

  function fermerPanneau() {
    if (!panneau || panneau.hidden) { return; }
    panneau.hidden = true;
    doc.documentElement.classList.remove('rg-ouvert');
    if (dernierFocus && dernierFocus.focus) { dernierFocus.focus(); }
  }

  function brancher() {
    var boutons = doc.querySelectorAll('[data-recherche-ouvrir]');
    for (var i = 0; i < boutons.length; i++) {
      boutons[i].addEventListener('click', ouvrir);
    }
  }

  if (doc.readyState === 'loading') { doc.addEventListener('DOMContentLoaded', brancher); } else { brancher(); }
})(document, window);
