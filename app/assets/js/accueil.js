/* Utile Partout — accueil : filtres ville / besoin / recherche.
   À l'arrivée, aucune fiche n'est affichée (accueil épuré). */
(function () {
  var city = '', cat = '', showAll = false;
  var q = document.getElementById('q');
  var results = document.getElementById('resultats');
  var cards = Array.prototype.slice.call(document.querySelectorAll('.fiche-card'));
  var count = document.getElementById('count');
  var noresult = document.getElementById('noresult');

  function norm(s) { return (s || '').toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, ''); }

  function filt() {
    var v = q ? norm(q.value.trim()) : '';
    var active = showAll || city || cat || v;
    results.hidden = !active;
    if (!active) return;
    var n = 0;
    cards.forEach(function (c) {
      var ok = (!city || c.dataset.city === city) && (!cat || c.dataset.cat === cat) && (!v || norm(c.dataset.search).indexOf(v) !== -1);
      c.hidden = !ok;
      if (ok) n++;
    });
    count.textContent = n + (n > 1 ? ' services trouvés' : (n === 1 ? ' service trouvé' : 'Aucun service trouvé'));
    noresult.style.display = n ? 'none' : 'block';
  }
  function pick(sel, val, attr) {
    document.querySelectorAll(sel).forEach(function (b) {
      var on = b.dataset[attr] === val;
      b.classList.toggle('on', on);
      b.setAttribute('aria-pressed', on ? 'true' : 'false');
    });
  }
  function scrollTo(id) {
    var el = document.getElementById(id);
    if (el) el.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }
  document.querySelectorAll('.city').forEach(function (b) {
    b.addEventListener('click', function () {
      city = city === b.dataset.city ? '' : b.dataset.city;
      pick('.city', city, 'city');
      filt();
      if (city) scrollTo('etape2');
    });
  });
  document.querySelectorAll('.need').forEach(function (b) {
    b.addEventListener('click', function () {
      cat = cat === b.dataset.cat ? '' : b.dataset.cat;
      pick('.need', cat, 'cat');
      filt();
      if (cat) scrollTo('resultats');
    });
  });
  document.getElementById('tout').addEventListener('click', function () {
    showAll = true; filt(); scrollTo('resultats');
  });
  document.getElementById('reset').addEventListener('click', function () {
    city = ''; cat = ''; showAll = false; if (q) q.value = '';
    pick('.city', '', 'city'); pick('.need', '', 'cat'); filt();
    scrollTo('etape1');
  });
  if (q) { q.addEventListener('input', filt); q.addEventListener('search', filt); }

  // Liens directs : index.html?ville=... ou index.html?besoin=... ou #resultats
  var p = new URLSearchParams(location.search);
  if (p.get('ville')) { city = p.get('ville'); pick('.city', city, 'city'); }
  if (p.get('besoin')) { cat = p.get('besoin'); pick('.need', cat, 'cat'); }
  if (location.hash === '#resultats') showAll = true;
  filt();
  if (location.hash === '#astuces') scrollTo('astuces');

  // Filtre rapide des villes (étape 1) : masque les boutons de ville qui ne correspondent pas.
  var fv = document.getElementById('filtre-ville');
  if (fv) {
    var etat = document.getElementById('filtre-ville-etat');
    var etatInitial = etat ? etat.textContent : '';
    var boutonsVille = Array.prototype.slice.call(document.querySelectorAll('#liste-villes .city'));
    var groupesVille = Array.prototype.slice.call(document.querySelectorAll('#liste-villes .city-group'));
    var filtrerVilles = function () {
      var t = norm(fv.value.trim());
      var mots = t.split(/\s+/).filter(Boolean);
      var n = 0;
      boutonsVille.forEach(function (b) {
        var nom = norm(b.dataset.nom || b.dataset.city);
        var ok = mots.every(function (m) { return nom.indexOf(m) !== -1; });
        b.hidden = !ok;
        if (ok) n++;
      });
      groupesVille.forEach(function (g) {
        g.hidden = !g.querySelector('.city:not([hidden])');
      });
      if (etat) {
        etat.textContent = !t ? etatInitial : (n > 1 ? n + ' villes trouvées' : (n === 1 ? '1 ville trouvée' : 'Aucune ville trouvée. Essayez un autre nom.'));
      }
    };
    fv.addEventListener('input', filtrerVilles);
    fv.addEventListener('search', filtrerVilles);
    var resetBtn = document.getElementById('reset');
    if (resetBtn) resetBtn.addEventListener('click', function () { fv.value = ''; filtrerVilles(); });
  }
})();
