/* PM3 Constructions & Contractors – site + admin behaviour (no dependencies) */
(function () {
  'use strict';
  var $ = function (s, c) { return (c || document).querySelector(s); };
  var $$ = function (s, c) { return Array.prototype.slice.call((c || document).querySelectorAll(s)); };
  var reduce = window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches;
  var csrf = ($('#csrf') || {}).value || '';
  var isTa = (document.documentElement.lang || 'en').toLowerCase().indexOf('ta') === 0;
  var TA = {
    status: 'நிலை: ',
    completed: 'நிறைவு: ',
    photo: 'புகைப்படம் ',
    filesSelected: ' கோப்புகள் தேர்ந்தெடுக்கப்பட்டன',
    required: 'இந்தப் புலம் கட்டாயமானது.',
    phone: 'சரியான 10 இலக்க இந்திய கைபேசி எண்ணை உள்ளிடவும்.',
    email: 'சரியான மின்னஞ்சல் முகவரியை உள்ளிடவும்.',
    descMin: 'உங்கள் தேவையை விவரிக்கவும் (குறைந்தது 15 எழுத்துகள்).',
    msgMin: 'குறைந்தது 10 எழுத்துகளில் ஒரு சிறிய செய்தியை எழுதவும்.',
    emailMethod: 'தயவுசெய்து உங்கள் மின்னஞ்சல் முகவரியை உள்ளிடவும் (தொடர்பு முறையாக மின்னஞ்சலைத் தேர்ந்தெடுத்துள்ளீர்கள்).',
    phoneOrEmail: 'பதிலளிக்க கைபேசி எண் அல்லது மின்னஞ்சலை உள்ளிடவும்.',
    fileLarge: 'கோப்பு 16 MB-ஐ விட பெரியதாக உள்ளது.',
    fixFields: 'குறிப்பிடப்பட்ட புலங்களைச் சரி செய்யவும்.',
    unexpected: 'எதிர்பாராத சர்வர் பதில் (',
    genericErr: 'ஏதோ தவறு ஏற்பட்டது. மீண்டும் முயற்சிக்கவும்.',
    networkErr: 'இணையப் பிழை. உங்கள் இணைப்பைச் சரிபார்க்கவும் அல்லது எங்களை நேரடியாக அழைக்கவும்.'
  };
  function L(k, en) { return isTa && TA[k] ? TA[k] : en; }

  function el(tag, attrs, text) {
    var n = document.createElement(tag);
    if (attrs) Object.keys(attrs).forEach(function (k) { n.setAttribute(k, attrs[k]); });
    if (text != null) n.textContent = text;
    return n;
  }
  function readJSON(id) { var n = $('#' + id); try { return n ? JSON.parse(n.textContent) : {}; } catch (e) { return {}; } }

  /* ---------- toasts ---------- */
  function toast(msg, type) {
    var box = $('#toasts'); if (!box) return;
    var t = el('div', { 'class': 'toast ' + (type || 'success') }, msg);
    box.appendChild(t); dismiss(t, 5200);
  }
  function dismiss(t, ms) { setTimeout(function () { t.classList.add('out'); setTimeout(function () { t.remove(); }, 450); }, ms); }
  $$('.toast[data-auto]').forEach(function (t) { dismiss(t, 5500); });

  /* ---------- preloader ---------- */
  var pl = $('#preloader');
  function hidePl() { var n = pl; if (n) { pl = null; n.classList.add('done'); setTimeout(function () { n.remove(); }, 800); } }
  if (document.readyState === 'complete') setTimeout(hidePl, 350); else window.addEventListener('load', function () { setTimeout(hidePl, 450); });
  setTimeout(hidePl, 3000);

  /* ---------- nav, progress, back-to-top ---------- */
  var nav = $('#nav'), bar = $('#progress'), top = $('#toTop');
  function onScroll() {
    var y = window.scrollY, h = document.documentElement.scrollHeight - window.innerHeight;
    if (bar) bar.style.width = (h > 0 ? (y / h) * 100 : 0) + '%';
    if (nav) nav.classList.toggle('scrolled', y > 30);
    if (top) top.classList.toggle('show', y > 700);
  }
  window.addEventListener('scroll', onScroll, { passive: true }); onScroll();
  if (top) top.addEventListener('click', function () { window.scrollTo({ top: 0, behavior: reduce ? 'auto' : 'smooth' }); });

  var burger = $('#burger'), menu = $('#menu');
  if (burger && menu) {
    var setMenu = function (open) {
      menu.classList.toggle('open', open); burger.setAttribute('aria-expanded', open);
      burger.querySelector('use').setAttribute('href', open ? '#i-x' : '#i-menu');
      document.body.style.overflow = open ? 'hidden' : '';
    };
    burger.addEventListener('click', function () { setMenu(!menu.classList.contains('open')); });
    $$('a', menu).forEach(function (a) { a.addEventListener('click', function () { setMenu(false); }); });
    document.addEventListener('keydown', function (e) { if (e.key === 'Escape') setMenu(false); });
  }

  /* ---------- reveal on scroll ---------- */
  var revealEls = $$('.reveal');
  if ('IntersectionObserver' in window && !reduce) {
    var io = new IntersectionObserver(function (es) {
      es.forEach(function (e) { if (e.isIntersecting) { e.target.classList.add('in'); io.unobserve(e.target); } });
    }, { threshold: 0.12, rootMargin: '0px 0px -40px 0px' });
    revealEls.forEach(function (n) { n.classList.add('reveal-init'); io.observe(n); });
  }

  /* ---------- counters (only real numbers from the page) ---------- */
  function countUp(n) {
    var to = parseInt(n.getAttribute('data-count'), 10) || 0;
    if (reduce || to === 0) { n.textContent = to; return; }
    var t0 = null, dur = 1400;
    (function step(ts) {
      if (!t0) t0 = ts; var p = Math.min((ts - t0) / dur, 1);
      n.textContent = Math.round(to * (1 - Math.pow(1 - p, 3)));
      if (p < 1) requestAnimationFrame(step);
    })(performance.now());
  }
  var counters = $$('[data-count]');
  if ('IntersectionObserver' in window) {
    var co = new IntersectionObserver(function (es) { es.forEach(function (e) { if (e.isIntersecting) { countUp(e.target); co.unobserve(e.target); } }); }, { threshold: 0.5 });
    counters.forEach(function (n) { co.observe(n); });
  } else counters.forEach(countUp);

  /* ---------- card spotlight + subtle tilt ---------- */
  if (window.matchMedia && matchMedia('(hover:hover) and (pointer:fine)').matches && !reduce) {
    $$('[data-tilt]').forEach(function (c) {
      c.addEventListener('mousemove', function (e) {
        var r = c.getBoundingClientRect(), x = (e.clientX - r.left) / r.width, y = (e.clientY - r.top) / r.height;
        c.style.setProperty('--mx', (x * 100) + '%'); c.style.setProperty('--my', (y * 100) + '%');
        c.style.transform = 'perspective(900px) rotateX(' + ((0.5 - y) * 5) + 'deg) rotateY(' + ((x - 0.5) * 6) + 'deg) translateY(-4px)';
      });
      c.addEventListener('mouseleave', function () { c.style.transform = ''; });
    });
  }

  /* ---------- Netflix rows ---------- */
  $$('.prow').forEach(function (row) {
    var track = $('.ptrack', row);
    $$('.row-nav button', row).forEach(function (b) {
      b.addEventListener('click', function () { track.scrollBy({ left: parseInt(b.dataset.dir, 10) * track.clientWidth * 0.8, behavior: 'smooth' }); });
    });
  });

  /* ---------- generic modal helpers ---------- */
  var lastFocus = null;
  function openModal(m) { lastFocus = document.activeElement; m.hidden = false; document.body.style.overflow = 'hidden'; var x = $('[data-close]', m); if (x) x.focus(); }
  function closeModal(m) { m.hidden = true; document.body.style.overflow = ''; if (lastFocus && lastFocus.focus) lastFocus.focus(); }
  $$('.modal').forEach(function (m) {
    m.addEventListener('click', function (e) { if (e.target === m || e.target.closest('[data-close]')) closeModal(m); });
  });
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape') $$('.modal').forEach(function (m) { if (!m.hidden) closeModal(m); }); });

  /* ---------- public project modal ---------- */
  var pmodal = $('#pmodal');
  if (pmodal) {
    var projects = readJSON('projects-data');
    var sceneFor = { 'civil-constructions': 'civil', 'wind-energy-works': 'wind', 'electrical-works': 'electrical', 'em-services': 'em' };
    var NS = 'http://www.w3.org/2000/svg';
    var showMain = function (p, i) {
      var main = $('#pm-main'); main.textContent = '';
      if (p.images && p.images.length) { var im = el('img', { src: p.images[i].url, alt: p.title }); main.appendChild(im); }
      else {
        var svg = document.createElementNS(NS, 'svg'), use = document.createElementNS(NS, 'use');
        svg.setAttribute('class', 'scene'); use.setAttribute('href', '#scene-' + (sceneFor[p.category] || 'civil'));
        use.setAttribute('width', '100%'); use.setAttribute('height', '100%'); svg.appendChild(use); main.appendChild(svg);
      }
      $$('#pm-thumbs button').forEach(function (b, k) { b.classList.toggle('on', k === i); });
    };
    var openProject = function (id) {
      var p = projects[id]; if (!p) return;
      $('#pm-title').textContent = p.title; $('#pm-cat').textContent = p.category_label;
      $('#pm-loc').textContent = ''; var l = $('#pm-loc');
      var ico = document.createElementNS(NS, 'svg'), u = document.createElementNS(NS, 'use'); ico.setAttribute('class', 'ic'); u.setAttribute('href', '#i-pin'); ico.appendChild(u); l.appendChild(ico); l.appendChild(document.createTextNode(p.location));
      $('#pm-status').textContent = L('status', 'Status: ') + p.status; $('#pm-date').textContent = p.completed_on ? L('completed', 'Completed: ') + p.completed_on : '';
      $('#pm-short').textContent = p.short_desc; $('#pm-details').textContent = p.details;
      $('#pm-sample').hidden = !p.is_sample;
      $('#pm-quote').setAttribute('href', '/quote?service=' + encodeURIComponent(p.category));
      var wa = $('.wa-float'); if (wa) $('#pm-wa').setAttribute('href', wa.getAttribute('href').split('?')[0] + '?text=' + encodeURIComponent('Hello PM3, I saw the project "' + p.title + '" on your website and would like to discuss a similar project.'));
      var th = $('#pm-thumbs'); th.textContent = '';
      if (p.images && p.images.length > 1) p.images.forEach(function (im, i) {
        var b = el('button', { type: 'button', 'aria-label': L('photo', 'Photo ') + (i + 1) }); b.appendChild(el('img', { src: im.url, alt: '' }));
        b.addEventListener('click', function () { showMain(p, i); }); th.appendChild(b);
      });
      showMain(p, 0); openModal(pmodal);
    };
    document.addEventListener('click', function (e) {
      var t = e.target.closest('[data-project]'); if (t && !t.closest('.modal')) openProject(t.dataset.project);
    });
    document.addEventListener('keydown', function (e) {
      if ((e.key === 'Enter' || e.key === ' ') && e.target.classList && e.target.classList.contains('pcard')) { e.preventDefault(); openProject(e.target.dataset.project); }
    });
  }

  /* ---------- file input label ---------- */
  $$('input[type=file]').forEach(function (inp) {
    inp.addEventListener('change', function () {
      var lab = $('label.drop[for="' + inp.id + '"]'); if (!lab) return;
      var span = $('span', lab), n = inp.files.length;
      span.textContent = n === 0 ? span.dataset.orig || span.textContent : (n === 1 ? inp.files[0].name : n + L('filesSelected', ' files selected'));
      lab.classList.toggle('has', n > 0);
    });
  });
  $$('label.drop span').forEach(function (s) { s.dataset.orig = s.textContent; });

  /* ---------- AJAX forms with validation ---------- */
  function setError(field, msg) {
    if (!field) return; field.classList.toggle('bad', !!msg);
    var e = $('.err', field); if (e) e.textContent = msg || '';
  }
  var EMAIL = /^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$/;
  function normPhone(v) { var d = (v || '').replace(/\D/g, ''); if (d.length === 12 && d.indexOf('91') === 0) d = d.slice(2); else if (d.length === 11 && d[0] === '0') d = d.slice(1); return /^[6-9]\d{9}$/.test(d) ? d : null; }

  function validate(form) {
    var ok = true, first = null;
    $$('.field', form).forEach(function (f) {
      var inp = $('input:not([type=radio]):not([type=file]), select, textarea', f), msg = '';
      if (!inp) return;
      var v = (inp.value || '').trim();
      if (inp.required && !v) msg = L('required', 'This field is required.');
      else if (inp.name === 'phone' && v && !normPhone(v)) msg = L('phone', 'Enter a valid 10-digit Indian mobile number.');
      else if (inp.type === 'email' && v && !EMAIL.test(v)) msg = L('email', 'Enter a valid email address.');
      else if (inp.name === 'description' && v.length < 15) msg = L('descMin', 'Please describe your requirement (at least 15 characters).');
      else if (inp.name === 'message' && v.length < 10) msg = L('msgMin', 'Please write a short message (at least 10 characters).');
      setError(f, msg); if (msg) { ok = false; first = first || inp; }
    });
    var m = form.elements.contact_method;
    if (m && form.elements.email && m.value === 'Email' && !form.elements.email.value.trim()) {
      setError(form.elements.email.closest('.field'), L('emailMethod', 'Please enter your email (you chose Email as the contact method).')); ok = false; first = first || form.elements.email;
    }
    if (form.id === 'contactForm' && !form.elements.phone.value.trim() && !form.elements.email.value.trim()) {
      setError(form.elements.phone.closest('.field'), L('phoneOrEmail', 'Enter a mobile number or an email so we can reply.')); ok = false; first = first || form.elements.phone;
    }
    var doc = form.elements.document;
    if (doc && doc.files.length && doc.files[0].size > 16 * 1024 * 1024) { setError(doc.closest('.field'), L('fileLarge', 'File is larger than 16 MB.')); ok = false; }
    if (first) first.focus();
    return ok;
  }

  $$('form[data-ajax]').forEach(function (form) {
    $$('input, select, textarea', form).forEach(function (i) { i.addEventListener('input', function () { setError(i.closest('.field'), ''); }); });
    form.addEventListener('submit', function (e) {
      e.preventDefault();
      if (!validate(form)) { toast(L('fixFields', 'Please correct the highlighted fields.'), 'error'); return; }
      var btn = $('button[type=submit]', form); btn.classList.add('loading');
      fetch(form.action, { method: 'POST', body: new FormData(form), headers: { 'X-Requested-With': 'fetch', 'X-CSRF-Token': csrf }, credentials: 'same-origin' })
        .then(function (r) { return r.json().catch(function () { return { ok: false, message: L('unexpected', 'Unexpected server response (') + r.status + ').' }; }); })
        .then(function (d) {
          btn.classList.remove('loading');
          if (d.ok) {
            if (form.id === 'quoteForm') {
              $('#sName').textContent = d.name || ''; $('#sId').textContent = d.enquiry_id; $('#sMethod').textContent = d.method || '';
              $('#sWa').setAttribute('href', d.whatsapp || '#');
              var s = $('#quoteSuccess'); form.hidden = true; var side = $('.side'); if (side) side.hidden = true; s.hidden = false;
              s.scrollIntoView({ behavior: reduce ? 'auto' : 'smooth', block: 'center' });
            } else { form.reset(); toast(d.message, 'success'); }
          } else {
            if (d.errors) Object.keys(d.errors).forEach(function (k) { var i = form.elements[k]; if (i) setError((i.length && i[0] ? i[0] : i).closest('.field'), d.errors[k]); });
            toast(d.message || L('genericErr', 'Something went wrong. Please try again.'), 'error');
          }
        })
        .catch(function () { btn.classList.remove('loading'); toast(L('networkErr', 'Network error. Please check your connection or call us directly.'), 'error'); });
    });
  });

  /* ======================= ADMIN ======================= */
  $$('form[data-confirm]').forEach(function (f) {
    f.addEventListener('submit', function (e) { if (!window.confirm(f.dataset.confirm)) e.preventDefault(); });
  });
  var side = $('#admSide'), ab = $('#admBurger');
  if (side && ab) { ab.addEventListener('click', function () { side.classList.toggle('open'); }); document.addEventListener('click', function (e) { if (side.classList.contains('open') && !side.contains(e.target) && !ab.contains(e.target)) side.classList.remove('open'); }); }
  document.addEventListener('click', function (e) { $$('details.menu-pop[open]').forEach(function (d) { if (!d.contains(e.target)) d.removeAttribute('open'); }); });

  // enquiries
  var enqModal = $('#enqModal');
  if (enqModal) {
    var enq = readJSON('adm-enquiries');
    document.addEventListener('click', function (e) {
      var b = e.target.closest('[data-enq]'); if (!b) return;
      var d = enq[b.dataset.enq]; if (!d) return;
      $('#enqTitle').textContent = 'Enquiry ' + d.enquiry_id;
      var g = $('#enqBody'); g.textContent = '';
      [['Customer', d.name], ['Phone', d.phone], ['Email', d.email || '—'], ['Service Required', d.service_name], ['Project Location', d.project_location],
       ['Project Type', d.project_type], ['Estimated Budget', d.budget || '—'], ['Preferred Contact', d.contact_method], ['Submitted', d.created_ist], ['Last Updated', d.updated_ist],
       ['Project Description', d.description, true]].forEach(function (r) {
        var w = el('div', r[2] ? { 'class': 'full' } : null); w.appendChild(el('span', { 'class': 'k' }, r[0])); w.appendChild(el('p', null, r[1])); g.appendChild(w);
      });
      if (d.doc_url) { var w = el('div', { 'class': 'full' }); w.appendChild(el('span', { 'class': 'k' }, 'Attached Document')); var a = el('a', { href: d.doc_url, 'class': 'btn btn-ghost btn-xs' }, 'Download ' + (d.document_name || 'document')); w.appendChild(a); g.appendChild(w); }
      var c = $('#enqContact'); c.textContent = '';
      [['Call', d.tel, 'btn-ghost'], ['WhatsApp', d.wa, 'btn-wa'], ['Email', d.mailto, 'btn-ghost']].forEach(function (x) {
        if (!x[1]) return; var a = el('a', { href: x[1], 'class': 'btn btn-sm ' + x[2] }, x[0]); if (x[0] === 'WhatsApp') { a.target = '_blank'; a.rel = 'noopener'; } c.appendChild(a);
      });
      var f = $('#enqForm'); f.action = '/admin/enquiries/' + d.id + '/update'; $('#enqStatus').value = d.status; $('#enqNotes').value = d.admin_notes || '';
      openModal(enqModal); if (b.dataset.focus === 'status') setTimeout(function () { $('#enqStatus').focus(); }, 60);
    });
  }

  // projects
  var projModal = $('#projModal');
  if (projModal) {
    var projs = readJSON('adm-projects'), pf = $('#projForm');
    var fill = function (p) {
      p = p || {}; $('#projTitleH').textContent = p.id ? 'Edit Project' : 'Add Project';
      $('#pf-id').value = p.id || ''; $('#pf-title').value = p.title || ''; $('#pf-loc').value = p.location || '';
      if (p.category) $('#pf-cat').value = p.category; $('#pf-short').value = p.short_desc || ''; $('#pf-details').value = p.details || '';
      $('#pf-status').value = p.status || 'Completed'; $('#pf-date').value = p.completed_on || '';
      $('#pf-feat').checked = !!p.is_featured; $('#pf-pub').checked = p.id ? !!p.is_published : true; $('#pf-sample').checked = !!p.is_sample;
      $('#pf-img').value = ''; $('#pfDrop').textContent = 'Choose one or more photographs'; $('label.drop', pf).classList.remove('has');
    };
    $('#newProject').addEventListener('click', function () { fill(); openModal(projModal); });
    document.addEventListener('click', function (e) { var b = e.target.closest('[data-proj]'); if (b) { fill(projs[b.dataset.proj]); openModal(projModal); } });
  }
  // services
  var svcModal = $('#svcModal');
  if (svcModal) {
    var svcs = readJSON('adm-services');
    var fillS = function (s) {
      s = s || {}; $('#svcTitleH').textContent = s.id ? 'Edit Service' : 'Add Service'; $('#sf-id').value = s.id || '';
      $('#sf-title').value = s.title || ''; $('#sf-short').value = s.short_desc || ''; $('#sf-long').value = s.long_desc || ''; $('#sf-points').value = s.points || '';
      $('#sf-icon').value = s.icon || 'civil'; $('#sf-order').value = s.sort_order != null ? s.sort_order : 10; $('#sf-active').checked = s.id ? !!s.is_active : true;
    };
    $('#newService').addEventListener('click', function () { fillS(); openModal(svcModal); });
    document.addEventListener('click', function (e) { var b = e.target.closest('[data-svc]'); if (b) { fillS(svcs[b.dataset.svc]); openModal(svcModal); } });
  }
  // customers
  var custModal = $('#custModal');
  if (custModal) {
    var custs = readJSON('adm-customers');
    document.addEventListener('click', function (e) {
      var b = e.target.closest('[data-cust]'); if (!b) return; var c = custs[b.dataset.cust]; if (!c) return;
      $('#custForm').action = '/admin/customers/' + c.id + '/update'; $('#cf-name').value = c.name; $('#cf-phone').value = c.phone; $('#cf-email').value = c.email || ''; $('#cf-notes').value = c.notes || '';
      openModal(custModal);
    });
  }
})();
