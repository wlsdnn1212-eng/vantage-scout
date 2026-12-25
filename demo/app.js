/* VANTAGE — dashboard application (vanilla JS, no build step)
   Reads the aggregated payload (embedded gzip+base64 in single.html, or data.json in dev). */
(function () {
  'use strict';

  const $ = (s, el) => (el || document).querySelector(s);
  const $$ = (s, el) => Array.from((el || document).querySelectorAll(s));
  const NF = new Intl.NumberFormat('en-US');
  const num = (n) => NF.format(Math.round(n));
  const pct = (x, d = 0) => (x * 100).toFixed(d) + '%';
  const clamp = (x, a, b) => Math.max(a, Math.min(b, x));

  // ════════════════════════════════════════════════════════════════════════
  // Data loading
  // ════════════════════════════════════════════════════════════════════════
  async function loadData() {
    if (window.__VANTAGE_B64__) {
      const bin = Uint8Array.from(atob(window.__VANTAGE_B64__), (c) => c.charCodeAt(0));
      const stream = new Blob([bin]).stream().pipeThrough(new DecompressionStream('gzip'));
      const text = await new Response(stream).text();
      return JSON.parse(text);
    }
    const r = await fetch('data.json');
    return await r.json();
  }

  const IMG_INLINE = window.__VANTAGE_IMG__ || {};
  const imgSrc = (name) => {
    if (IMG_INLINE[name]) return IMG_INLINE[name];
    const stem = String(name).replace(/\.webp$/, '');
    if (IMG_INLINE[stem]) return IMG_INLINE[stem];
    return 'img/' + (/\.[a-z]+$/.test(name) ? name : name + '.webp');
  };
  const imgCache = {};
  function getImg(name) {
    if (!imgCache[name]) {
      const im = new Image();
      im.src = imgSrc(name);
      imgCache[name] = im;
    }
    return imgCache[name];
  }

  // ════════════════════════════════════════════════════════════════════════
  // State
  // ════════════════════════════════════════════════════════════════════════
  let D = null;
  const S = {
    tab: 'utility',
    team: 0, map: 0, side: 'd', util: null,
    cat: 'All', q: '',
    layers: { heat: true, aim: true, labels: true, spots: true },
    ss: 'Cloud9',
  };
  let IX = {}; // indexes

  function buildIndexes() {
    IX.teamById = {};
    D.teams.forEach((t, i) => { IX.teamById[t.id] = i; });
    IX.mapById = {};
    D.maps.forEach((m, i) => { IX.mapById[m.id] = i; m.index = i; });
    IX.playerById = {};
    D.players.forEach((p, i) => { IX.playerById[p.id] = i; });
    IX.agentByKey = {};
    D.agents.forEach((a, i) => { IX.agentByKey[a.id] = i; });
    // team → list of {k, ti, mi, sd, ui, H}
    IX.heatByTeam = D.teams.map(() => []);
    IX.heatByTeamMapSide = {};
    for (const k in D.heat) {
      const p = k.split('|');
      const ti = +p[0], mi = +p[1], sd = p[2], ui = +p[3];
      const rec = { k, ti, mi, sd, ui, H: D.heat[k] };
      IX.heatByTeam[ti].push(rec);
      const kk = ti + '|' + mi + '|' + sd;
      (IX.heatByTeamMapSide[kk] = IX.heatByTeamMapSide[kk] || []).push(rec);
    }
  }

  const heatKey = (ti, mi, sd, ui) => ti + '|' + mi + '|' + sd + '|' + ui;
  const getHeat = (ti, mi, sd, ui) => D.heat[heatKey(ti, mi, sd, ui)];
  const getDen = (ti, mi, sd) => D.rounds_den[ti + '|' + mi + '|' + sd] || [0, 0];

  // ════════════════════════════════════════════════════════════════════════
  // Geometry / naming helpers
  // ════════════════════════════════════════════════════════════════════════
  const GRID = () => D.grid;
  function cellCenter(cid) {
    const g = GRID();
    const cx = cid % g.w, cy = Math.floor(cid / g.w);
    return [cx * g.cell - g.offset + g.cell / 2, cy * g.cell - g.offset + g.cell / 2];
  }
  function cellOfWorld(wx, wy) {
    const g = GRID();
    const cx = Math.floor((wx + g.offset) / g.cell);
    const cy = Math.floor((wy + g.offset) / g.cell);
    if (cx < 0 || cy < 0 || cx >= g.w || cy >= g.w) return -1;
    return cy * g.w + cx;
  }

  function calloutOf(map, wx, wy) {
    let best = null, bd = Infinity;
    for (const c of map.callouts) {
      const dx = c[0] - wx, dy = c[1] - wy;
      const d = dx * dx + dy * dy;
      if (d < bd) { bd = d; best = c; }
    }
    if (!best) return '';
    return calloutLabel(best[2], best[3]);
  }
  function calloutLabel(sup, rn) {
    if (!rn) return sup || '';
    if (sup === 'A' || sup === 'B' || sup === 'C' || sup === 'D') {
      return rn.toLowerCase() === 'site' ? sup + ' Site' : sup + ' ' + rn;
    }
    if (sup === 'Mid') return 'Mid ' + rn;
    if (/attacker/i.test(sup)) return 'Atk ' + rn;
    if (/defender/i.test(sup)) return 'Def ' + rn;
    return rn;
  }
  function calloutOfCell(map, cid) {
    const [wx, wy] = cellCenter(cid);
    return calloutOf(map, wx, wy);
  }

  // transform world → canvas pixel for a map at canvas size S
  // (the silhouette bounding box is cropped to use the square canvas fully)
  function mapTf(map, S) {
    const k = S / map.size;
    const v = map.view;
    if (v) {
      const vx0 = v[0], vy0 = v[1], vw = v[2] - v[0], vh = v[3] - v[1];
      const vmax = Math.max(vw, vh);
      const k2 = S / vmax;
      const padX = (S - vw * k2) / 2, padY = (S - vh * k2) / 2;
      return {
        sx: map.tf.sx * k2, tx: (map.tf.tx - vx0) * k2 + padX,
        sy: map.tf.sy * k2, ty: (map.tf.ty - vy0) * k2 + padY,
        img: { dx: -vx0 * k2 + padX, dy: -vy0 * k2 + padY, dw: map.size * k2, dh: map.size * k2 },
      };
    }
    return { sx: map.tf.sx * k, tx: map.tf.tx * k, sy: map.tf.sy * k, ty: map.tf.ty * k, img: { dx: 0, dy: 0, dw: S, dh: S } };
  }
  const toPx = (tf, wx, wy) => [tf.sx * wy + tf.tx, -tf.sy * wx + tf.ty];

  function wilson(k, n) {
    if (!n) return [0, 0];
    const z = 1.96, p = k / n;
    const den = 1 + z * z / n;
    const c = (p + z * z / (2 * n)) / den;
    const hw = z * Math.sqrt((p * (1 - p) + z * z / (4 * n)) / n) / den;
    return [Math.max(0, c - hw), Math.min(1, c + hw)];
  }

  function sideWord(sd) { return sd === 'a' ? 'Attack' : 'Defense'; }
  function teamName(ti) { return D.teams[ti] ? D.teams[ti].name : '—'; }
  function agentName(id) { const a = D.agents.find((x) => x.id === id); return a ? a.name : (id || ''); }
  function agentIcon(id) { const a = D.agents.find((x) => x.id === id); return a ? imgSrc(a.icon) : ''; }
  function playerName(pid) { const p = D.players[pid]; return p ? p.name : '—'; }
  function utilKey(u) { return u.id; }

  // ════════════════════════════════════════════════════════════════════════
  // Heatmap canvas renderer
  // ════════════════════════════════════════════════════════════════════════
  function heatColor(t, alphaBase) {
    t = clamp(t, 0, 1);
    const stops = [[0, 40, 214, 200], [0.45, 255, 209, 102], [0.78, 255, 128, 80], [1, 255, 79, 99]];
    let a = stops[0], b = stops[stops.length - 1];
    for (let i = 0; i < stops.length - 1; i++) {
      if (t >= stops[i][0] && t <= stops[i + 1][0]) { a = stops[i]; b = stops[i + 1]; break; }
    }
    const f = (t - a[0]) / (b[0] - a[0] || 1);
    const r = Math.round(a[1] + (b[1] - a[1]) * f);
    const g = Math.round(a[2] + (b[2] - a[2]) * f);
    const bl = Math.round(a[3] + (b[3] - a[3]) * f);
    const al = (alphaBase == null ? 0.30 : alphaBase) + 0.62 * t;
    return 'rgba(' + r + ',' + g + ',' + bl + ',' + Math.min(1, al).toFixed(3) + ')';
  }

  let hoverState = null;

  function drawCanvas(canvasId, mapIdx, cells, opts) {
    const cv = document.getElementById(canvasId);
    if (!cv) return;
    const ctx = cv.getContext('2d');
    const S = cv.width;
    const map = D.maps[mapIdx];
    const tf = mapTf(map, S);
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.clearRect(0, 0, S, S);
    ctx.fillStyle = '#060a11';
    ctx.fillRect(0, 0, S, S);

    // map silhouette
    const im = getImg(map.img);
    if (im.complete && im.naturalWidth) {
      ctx.globalAlpha = 0.92;
      ctx.drawImage(im, tf.img.dx, tf.img.dy, tf.img.dw, tf.img.dh);
      ctx.globalAlpha = 1;
    } else {
      im.addEventListener('load', () => drawCanvas(canvasId, mapIdx, cells, opts), { once: true });
    }
    // subtle cool tint so heat pops
    ctx.fillStyle = 'rgba(8,14,26,0.28)';
    ctx.fillRect(0, 0, S, S);

    // heat layer (offscreen → blur)
    const cellsMap = new Map();
    if (opts.heat && cells && cells.length) {
      const off = document.createElement('canvas');
      off.width = S; off.height = S;
      const oc = off.getContext('2d');
      let max = 1;
      for (let i = 1; i < cells.length; i += 2) if (cells[i] > max) max = cells[i];
      const g = GRID();
      const wpx = g.cell * tf.sx * 1.12, hpx = g.cell * tf.sy * 1.12;
      for (let i = 0; i < cells.length; i += 2) {
        const cid = cells[i], n = cells[i + 1];
        cellsMap.set(cid, n);
        const [wx, wy] = cellCenter(cid);
        const [px, py] = toPx(tf, wx, wy);
        oc.fillStyle = heatColor(n / max);
        oc.fillRect(px - wpx / 2, py - hpx / 2, wpx, hpx);
      }
      ctx.save();
      ctx.filter = 'blur(' + (S * 0.016).toFixed(1) + 'px)';
      ctx.globalAlpha = 0.92;
      ctx.drawImage(off, 0, 0);
      ctx.restore();
      // crisp core pass
      ctx.save();
      ctx.globalAlpha = 0.32;
      ctx.globalCompositeOperation = 'lighter';
      ctx.drawImage(off, 0, 0);
      ctx.restore();
    }

    // callout labels
    if (opts.labels) {
      ctx.save();
      ctx.font = '600 ' + Math.round(S * 0.0135) + 'px Inter, sans-serif';
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      for (const c of map.callouts) {
        const [px, py] = toPx(tf, c[0], c[1]);
        if (px < 10 || py < 10 || px > S - 10 || py > S - 10) continue;
        const label = calloutLabel(c[2], c[3]);
        ctx.lineWidth = 3;
        ctx.strokeStyle = 'rgba(4,8,14,0.75)';
        ctx.strokeText(label, px, py);
        ctx.fillStyle = 'rgba(210,224,242,0.62)';
        ctx.fillText(label, px, py);
      }
      ctx.restore();
    }

    // hotspots
    if (opts.spots && opts.hotspots && opts.hotspots.length) {
      const hs = opts.hotspots;
      for (let i = hs.length - 1; i >= 0; i--) {
        const h = hs[i];
        const cid = h[0], n = h[1], rnd = h[2], tmed = h[3], dxp = h[4], dyp = h[5];
        const [wx, wy] = cellCenter(cid);
        const [px, py] = toPx(tf, wx, wy);
        // aim arrow
        if (opts.aim && (dxp || dyp)) {
          const dpx = tf.sx * (dyp / 100), dpy = -tf.sy * (dxp / 100);
          const len = Math.hypot(dpx, dpy) || 1;
          const L = S * 0.055;
          const ux = dpx / len, uy = dpy / len;
          const x0 = px + ux * (S * 0.022), y0 = py + uy * (S * 0.022);
          const x1 = px + ux * L, y1 = py + uy * L;
          ctx.save();
          ctx.strokeStyle = 'rgba(255,255,255,0.88)';
          ctx.fillStyle = 'rgba(255,255,255,0.88)';
          ctx.lineWidth = S * 0.0042;
          ctx.lineCap = 'round';
          ctx.beginPath(); ctx.moveTo(x0, y0); ctx.lineTo(x1, y1); ctx.stroke();
          // arrowhead
          const ah = S * 0.015;
          ctx.beginPath();
          ctx.moveTo(x1 + ux * ah, y1 + uy * ah);
          ctx.lineTo(x1 - uy * ah * 0.65, y1 + ux * ah * 0.65);
          ctx.lineTo(x1 + uy * ah * 0.65, y1 - ux * ah * 0.65);
          ctx.closePath(); ctx.fill();
          ctx.restore();
        }
        // marker
        const rad = S * (i === 0 ? 0.021 : 0.0175);
        ctx.save();
        if (i === 0) {
          ctx.beginPath();
          ctx.arc(px, py, rad * 1.75, 0, Math.PI * 2);
          ctx.strokeStyle = 'rgba(46,230,214,0.55)';
          ctx.lineWidth = S * 0.0035;
          ctx.setLineDash([S * 0.012, S * 0.01]);
          ctx.stroke();
          ctx.setLineDash([]);
        }
        ctx.beginPath();
        ctx.arc(px, py, rad, 0, Math.PI * 2);
        ctx.fillStyle = i === 0 ? 'rgba(46,230,214,0.95)' : 'rgba(10,18,30,0.9)';
        ctx.fill();
        ctx.lineWidth = S * 0.0035;
        ctx.strokeStyle = i === 0 ? '#04121a' : 'rgba(46,230,214,0.9)';
        ctx.stroke();
        ctx.font = '700 ' + Math.round(S * 0.019) + 'px "JetBrains Mono", monospace';
        ctx.textAlign = 'center';
        ctx.textBaseline = 'middle';
        ctx.fillStyle = i === 0 ? '#04121a' : '#c9fff8';
        ctx.fillText(String(i + 1), px, py + S * 0.001);
        ctx.restore();
      }
    }
    hoverState = { canvasId, map, tf, cellsMap, S };
  }

  function attachHover(canvasId, tipFn) {
    const cv = document.getElementById(canvasId);
    const tip = $('#tooltip');
    if (!cv) return;
    cv.onmousemove = (ev) => {
      if (!hoverState || hoverState.canvasId !== canvasId) return;
      const r = cv.getBoundingClientRect();
      const x = (ev.clientX - r.left) / r.width * hoverState.S;
      const y = (ev.clientY - r.top) / r.height * hoverState.S;
      const { tf, map } = hoverState;
      const wy = (x - tf.tx) / tf.sx;
      const wx = -(y - tf.ty) / tf.sy;
      const cid = cellOfWorld(wx, wy);
      const n = hoverState.cellsMap.get(cid);
      if (n == null) { tip.hidden = true; return; }
      const cl = calloutOfCell(map, cid);
      tip.innerHTML = '<b>' + escapeHtml(cl) + '</b><div class="tt-m">' + n + ' cast' + (n > 1 ? 's' : '') + ' in this cell</div>';
      tip.style.left = Math.min(ev.clientX + 14, window.innerWidth - 250) + 'px';
      tip.style.top = (ev.clientY + 14) + 'px';
      tip.hidden = false;
    };
    cv.onmouseleave = () => { tip.hidden = true; };
  }
  function escapeHtml(s) {
    return String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  }

  // cluster cells (for op heat) — 8-connected flood fill
  function clusterCells(cellsFlat) {
    const g = GRID();
    const count = new Map();
    for (let i = 0; i < cellsFlat.length; i += 2) count.set(cellsFlat[i], cellsFlat[i + 1]);
    const seen = new Set();
    const out = [];
    for (const cid of count.keys()) {
      if (seen.has(cid)) continue;
      const stack = [cid]; seen.add(cid);
      const members = [];
      while (stack.length) {
        const cur = stack.pop();
        members.push([cur, count.get(cur)]);
        const cy = Math.floor(cur / g.w), cx = cur % g.w;
        for (let dy = -1; dy <= 1; dy++) for (let dx = -1; dx <= 1; dx++) {
          if (!dx && !dy) continue;
          const nx = cx + dx, ny = cy + dy;
          if (nx < 0 || ny < 0 || nx >= g.w || ny >= g.w) continue;
          const nid = ny * g.w + nx;
          if (count.has(nid) && !seen.has(nid)) { seen.add(nid); stack.push(nid); }
        }
      }
      let tot = 0, sx = 0, sy = 0;
      for (const [m, n] of members) {
        const cy = Math.floor(m / g.w), cx = m % g.w;
        tot += n; sx += cx * n; sy += cy * n;
      }
      const mx = Math.round(sx / tot), my = Math.round(sy / tot);
      out.push({ cid: my * g.w + mx, n: tot, members: members.length });
    }
    out.sort((a, b) => b.n - a.n);
    return out;
  }

  // ════════════════════════════════════════════════════════════════════════
  // Controls
  // ════════════════════════════════════════════════════════════════════════
  function closePops() { $('#teamPop').hidden = true; $('#mapPop').hidden = true; }

  function setupControls() {
    // tabs
    $$('#tabs .tab').forEach((b) => b.addEventListener('click', () => switchTab(b.dataset.tab)));

    // team dropdown
    const teamBtn = $('#teamBtn');
    teamBtn.addEventListener('click', (e) => {
      e.stopPropagation();
      const pop = $('#teamPop'); const willOpen = pop.hidden;
      closePops(); pop.hidden = !willOpen;
      if (willOpen) { renderTeamList(); $('#teamSearch').focus(); }
    });
    $('#teamSearch').addEventListener('input', renderTeamList);
    // map dropdown
    $('#mapBtn').addEventListener('click', (e) => {
      e.stopPropagation();
      const pop = $('#mapPop'); const willOpen = pop.hidden;
      closePops(); pop.hidden = !willOpen;
      if (willOpen) renderMapList();
    });
    document.addEventListener('click', (e) => {
      if (!e.target.closest('.fld')) closePops();
    });

    // side segmented
    $$('#sideSeg button').forEach((b) => b.addEventListener('click', () => {
      S.side = b.dataset.side;
      $$('#sideSeg button').forEach((x) => x.classList.toggle('on', x === b));
      autoPickUtil();
      renderActive();
    }));

    // utility search
    $('#utilSearch').addEventListener('input', (e) => { S.q = e.target.value.trim().toLowerCase(); renderUtilList(); });

    // layer toggles
    $$('#layerToggles .layer').forEach((b) => b.addEventListener('click', () => {
      const k = b.dataset.layer; S.layers[k] = !S.layers[k];
      b.classList.toggle('on', S.layers[k]);
      renderUtility();
    }));

    // self scout seg
    $$('#ssSeg button').forEach((b) => b.addEventListener('click', () => {
      S.ss = b.dataset.ss;
      $$('#ssSeg button').forEach((x) => x.classList.toggle('on', x === b));
      renderSelfScout();
    }));
  }

  function switchTab(tab) {
    S.tab = tab;
    $$('#tabs .tab').forEach((b) => b.classList.toggle('on', b.dataset.tab === tab));
    $$('.tabpane').forEach((p) => p.classList.toggle('on', p.id === 'tab-' + tab));
    renderActive();
    window.scrollTo({ top: 0, behavior: 'smooth' });
  }

  function renderActive() {
    updateFilterLabels();
    if (S.tab === 'utility') renderUtility();
    else if (S.tab === 'operator') renderOperator();
    else if (S.tab === 'antistrat') renderAntiStrat();
    else if (S.tab === 'selfscout') renderSelfScout();
    else renderMethod();
  }

  function updateFilterLabels() {
    const t = D.teams[S.team], m = D.maps[S.map];
    $('#teamBtnTxt').innerHTML = escapeHtml(t.name) + (t.c9 ? '<span class="c9tag">C9</span>' : '');
    $('#mapBtnTxt').textContent = m.name;
    $('#scopeText').innerHTML = '<b>' + escapeHtml(t.name) + '</b><span class="dot"></span>' + escapeHtml(m.name) +
      '<span class="dot"></span>' + sideWord(S.side) +
      '<span class="dot"></span>' + num(t.games) + ' games · ' + num(t.rounds) + ' rounds · ' + num(t.casts) + ' casts';
    const ds = D.meta.dataset;
    $('#datasetChip').innerHTML = '<b>' + num(ds.series_total) + '</b> series · <b>' + num(ds.games_total) + '</b> games · <b>' +
      (ds.casts / 1e6).toFixed(2) + 'M</b> casts · <b>' + num(ds.rounds_valid) + '</b> rounds · <b>' + ds.events + '</b> events';
  }

  function renderTeamList() {
    const q = ($('#teamSearch').value || '').trim().toLowerCase();
    const box = $('#teamList');
    const rows = [];
    D.teams.forEach((t, i) => {
      if (q && !t.name.toLowerCase().includes(q)) return;
      rows.push('<button data-ti="' + i + '" class="' + (i === S.team ? 'on' : '') + '"><span>' + escapeHtml(t.name) +
        (t.c9 ? '<span class="c9tag">C9</span>' : '') + '</span><span class="r">' + t.games + 'g</span></button>');
    });
    box.innerHTML = rows.join('') || '<div class="empty">No team matches.</div>';
    $$('#teamList button').forEach((b) => b.addEventListener('click', () => {
      S.team = +b.dataset.ti; closePops(); autoPickUtil(); renderActive(); renderTeamList();
    }));
  }
  function renderMapList() {
    const box = $('#mapList');
    box.innerHTML = D.maps.map((m, i) =>
      '<button data-mi="' + i + '" class="' + (i === S.map ? 'on' : '') + '"><span>' + escapeHtml(m.name) +
      '</span><span class="r">' + m.games + 'g</span></button>').join('');
    $$('#mapList button').forEach((b) => b.addEventListener('click', () => {
      S.map = +b.dataset.mi; closePops(); autoPickUtil(); renderActive(); renderMapList();
    }));
  }

  // ---- util availability & auto-pick ------------------------------------
  function availableUtils(ti, mi, sd) {
    const out = [];
    D.utils.forEach((u, ui) => {
      const H = getHeat(ti, mi, sd, ui);
      if (H && H.n > 0) out.push({ ui, u, H });
    });
    out.sort((a, b) => b.H.n - a.H.n);
    return out;
  }
  function autoPickUtil() {
    const list = availableUtils(S.team, S.map, S.side);
    if (S.util != null && list.some((x) => x.ui === S.util)) return;
    if (!list.length) { S.util = null; return; }
    const placeables = list.filter((x) => x.u.cat === 'Placeable');
    const pool = placeables.length ? placeables : list;
    pool.sort((a, b) => (b.H.r - a.H.r) || (b.H.n - a.H.n));
    S.util = pool[0].ui;
  }

  // ════════════════════════════════════════════════════════════════════════
  // UTILITY MAP TAB
  // ════════════════════════════════════════════════════════════════════════
  function renderUtility() {
    renderCatChips();
    renderUtilList();
    const map = D.maps[S.map];
    const t = D.teams[S.team];
    const list = availableUtils(S.team, S.map, S.side);
    if (!S.util || !list.some((x) => x.ui === S.util)) autoPickUtil();

    // map chips
    $('#mapChips').innerHTML =
      '<span class="chip map">' + escapeHtml(map.name) + '</span>' +
      '<span class="chip side ' + S.side + '">' + sideWord(S.side) + '</span>' +
      '<span class="chip">' + escapeHtml(t.name) + '</span>';
    $('#mapNote').innerHTML = '<span>400-unit grid · caster position at cast (GRID supplement) · aim arrows = mean view direction</span>';

    if (S.util == null) {
      drawCanvas('mapCanvas', S.map, [], { heat: false, labels: S.layers.labels, spots: false, hotspots: [] });
      $('#phaseBars').innerHTML = '';
      $('#phasePeak').textContent = '';
      $('#report').innerHTML = '<div class="empty">No utility casts for this team · map · side.<br>Try another map or side.</div>';
      attachHover('mapCanvas');
      return;
    }
    const u = D.utils[S.util];
    const H = getHeat(S.team, S.map, S.side, S.util);
    const den = getDen(S.team, S.map, S.side);

    drawCanvas('mapCanvas', S.map, H.c, {
      heat: S.layers.heat, aim: S.layers.aim, labels: S.layers.labels, spots: S.layers.spots, hotspots: H.h,
    });
    attachHover('mapCanvas');
    renderPhaseBars(H, den);
    renderReport(u, H, den, map, t);
  }

  function renderCatChips() {
    const cats = ['All'].concat(D.meta.category_order);
    $('#catChips').innerHTML = cats.map((c) =>
      '<button data-cat="' + c + '" class="' + (S.cat === c ? 'on' : '') + '">' + c + '</button>').join('');
    $$('#catChips button').forEach((b) => b.addEventListener('click', () => { S.cat = b.dataset.cat; renderCatChips(); renderUtilList(); }));
  }

  function renderUtilList() {
    const list = availableUtils(S.team, S.map, S.side);
    const q = S.q;
    const filtered = list.filter((x) => (S.cat === 'All' || x.u.cat === S.cat) &&
      (!q || (x.u.name + ' ' + x.u.aName + ' ' + x.u.ab).toLowerCase().includes(q)));
    // order: category order then casts
    const catOrder = D.meta.category_order;
    filtered.sort((a, b) => (catOrder.indexOf(a.u.cat) - catOrder.indexOf(b.u.cat)) || (b.H.n - a.H.n));
    $('#utilCount').textContent = filtered.length + ' / ' + list.length;
    $('#utilList').innerHTML = filtered.map((x) => {
      const u = x.u;
      const on = x.ui === S.util ? ' on' : '';
      return '<button class="utilrow' + on + '" data-ui="' + x.ui + '">' +
        '<img loading="lazy" src="' + imgSrc(agentIconFile(u.a)) + '" alt="">' +
        '<div><div class="un">' + escapeHtml(u.name) + '</div><div class="ua">' + escapeHtml(u.aName) + ' · <span class="catTag cat-' + u.cat + '">' + u.cat + '</span></div></div>' +
        '<div class="um"><b>' + num(x.H.n) + '</b> casts<br>' + x.H.r + ' rds</div></button>';
    }).join('') || '<div class="empty">Nothing in this filter.</div>';
    $$('#utilList .utilrow').forEach((b) => b.addEventListener('click', () => {
      S.util = +b.dataset.ui; renderUtility();
    }));
  }
  function agentIconFile(agentId) {
    const a = D.agents.find((x) => x.id === agentId);
    return a ? a.icon : '';
  }

  function renderPhaseBars(H, den) {
    const labels = D.meta.cast_phases;
    const ph = H.ph || [];
    const max = Math.max(1, ...ph);
    const total = ph.reduce((a, b) => a + b, 0) || 1;
    let peak = 0; ph.forEach((v, i) => { if (v > ph[peak]) peak = i; });
    $('#phaseBars').innerHTML = ph.map((v, i) =>
      '<div class="pbar' + (i === peak ? ' peak' : '') + '" title="' + labels[i] + ' — ' + v + ' casts">' +
      '<div class="pv">' + v + '</div>' +
      '<div class="pb" style="height:' + Math.max(3, Math.round(v / max * 100)) + '%"></div>' +
      '<div class="pl">' + labels[i].replace('s', '') + '</div></div>').join('');
    $('#phasePeak').textContent = 'peak ' + labels[peak] + ' · ' + pct(ph[peak] / total) + ' of casts · 0s = buy-phase placement';
  }

  function renderReport(u, H, den, map, team) {
    const hs = H.h || [];
    const top = hs[0];
    const topCall = top ? calloutOfCell(map, top[0]) : '—';
    const topShare = top ? top[1] / H.n : 0;
    const ci = top ? wilson(top[1], H.n) : [0, 0];
    const roundShare = den[0] ? H.r / den[0] : 0;
    const wr = H.r ? H.w / H.r : 0;
    const base = den[0] ? den[1] / den[0] : 0;

    const hotRows = hs.map((h, i) => {
      const call = calloutOfCell(map, h[0]);
      const share = h[1] / H.n;
      const w = Math.max(4, Math.round(share / Math.max(1e-9, topShare) * 100));
      const dir = Math.atan2(-(h[4] / 100), (h[5] / 100));
      const arrow = (h[4] || h[5]) ? '<svg width="10" height="10" viewBox="0 0 10 10" style="transform:rotate(' + (dir * 180 / Math.PI).toFixed(0) + 'deg);opacity:.8"><path d="M1 5h7M5 2l3 3-3 3" stroke="#ffd166" stroke-width="1.6" fill="none" stroke-linecap="round" stroke-linejoin="round"/></svg>' : '';
      return '<div class="hotrow"><span class="rank">' + (i + 1) + '</span><span class="hn">' + escapeHtml(call) + '</span>' +
        '<span class="hs">' + pct(share) + '</span>' +
        '<div class="hbar"><i style="width:' + w + '%"></i></div>' +
        '<div class="hm">' + num(h[1]) + ' casts · ' + h[2] + ' rounds · ~' + h[3] + 's ' + arrow + '</div></div>';
    }).join('');

    const players = (H.p || []).map((pp) => {
      const p = D.players[pp[0]];
      return '<div class="whorow"><span>' + escapeHtml(p ? p.name : '—') + '</span><span class="num">' + num(pp[1]) + ' casts</span></div>';
    }).join('');

    const readout = buildReadout(u, H, den, map, team, topCall, topShare, wr, base);

    $('#report').innerHTML =
      '<div class="utilhead"><img src="' + imgSrc(agentIconFile(u.a)) + '" alt=""><div>' +
      '<div class="uh-name">' + escapeHtml(u.name) + '</div>' +
      '<div class="uh-agent">' + escapeHtml(u.aName) + ' <span class="catTag cat-' + u.cat + '">' + u.cat + '</span></div>' +
      '</div></div>' +
      '<div class="uh-desc">' + escapeHtml(u.desc || '') + '</div>' +
      '<div class="bigstat"><div class="bsnum">' + pct(topShare) + '</div>' +
      '<div class="bslab">of casts land in their <b>#1 spot</b> — <b>' + escapeHtml(topCall) + '</b></div>' +
      '<div class="bssub">' + (top ? num(top[1]) + ' casts · ' + top[2] + ' rounds · 95% CI ' + pct(ci[0]) + '–' + pct(ci[1]) : '') + '</div></div>' +
      '<div class="sectitle">Hotspots — cast clusters</div><div class="hotlist">' + hotRows + '</div>' +
      '<div class="sectitle">Evidence</div>' +
      '<div class="evgrid">' +
      '<div class="ev"><div class="evn">' + num(H.n) + '</div><div class="evl">casts</div><div class="evs">' + num(H.s) + ' series</div></div>' +
      '<div class="ev"><div class="evn">' + num(H.r) + '<small> / ' + num(den[0]) + '</small></div><div class="evl">rounds used</div><div class="evs">' + pct(roundShare) + ' of rounds on this map &amp; side</div></div>' +
      '<div class="ev"><div class="evn">' + pct(wr) + '</div><div class="evl">win rate when cast</div><div class="evs">baseline ' + pct(base) + ' (' + H.r + ' rds, descriptive)</div></div>' +
      '<div class="ev"><div class="evn">' + (top && top[3] === 0 ? '0s' : '~' + (top ? top[3] : 0) + 's') + '</div><div class="evl">median cast time</div><div class="evs">' + (top && top[3] === 0 ? 'placed in the buy phase' : '#1 hotspot · after action start') + '</div></div>' +
      '</div>' +
      '<div class="sectitle">Who casts it</div><div class="who">' + (players || '<div class="whorow"><span class="muted">—</span></div>') + '</div>' +
      '<div class="readout"><div class="ro-h">Coach readout</div>' + readout + '</div>' +
      '<div class="notes">Evidence: ' + num(H.n) + ' casts across ' + H.r + ' rounds and ' + H.s + ' series · 95% Wilson CI on the #1 spot share · ' +
      'positions are the caster\u2019s interpolated cast position (GRID supplement), aim shown as mean view vector. Casts are attributed to the round they belong to via the round-start (freeze-time) timestamp — buy-phase placements count as 0s. Landing spots are not recorded by GRID and are not inferred here.</div>';
  }

  function buildReadout(u, H, den, map, team, topCall, topShare, wr, base) {
    const tname = team.name;
    const hs = H.h || [];
    const top = hs[0];
    const roundShare = den[0] ? H.r / den[0] : 0;
    const labels = D.meta.cast_phases;
    const ph = H.ph || [];
    let peak = 0; ph.forEach((v, i) => { if (v > ph[peak]) peak = i; });
    const tot = ph.reduce((a, b) => a + b, 0) || 1;
    const p1 = (H.p && H.p[0]) ? D.players[H.p[0][0]] : null;
    let s = '<b>' + escapeHtml(tname) + '</b> on <b>' + escapeHtml(map.name) + '</b> ' + sideWord(S.side) +
      ':' + ' <b>' + escapeHtml(u.aName) + '</b>\u2019s <b>' + escapeHtml(u.name) + '</b> shows up in <b>' + H.r + ' of ' + den[0] + ' rounds</b> (' + pct(roundShare) + ').';
    if (top) {
      s += ' The setup repeats: <b>' + pct(topShare) + '</b> of casts (' + num(top[1]) + ' casts, ' + top[2] + ' rounds) sit in one spot — <b>' + escapeHtml(topCall) + '</b>, ' + (top[3] === 0 ? 'placed in the <b>buy phase</b> (0s)' : 'around <b>' + top[3] + 's</b> into the round') + '.';
    }
    s += ' <b>' + labels[peak] + '</b> carries ' + pct(ph[peak] / tot) + ' of casts.';
    s += ' When it is cast ' + escapeHtml(tname) + ' win <b>' + pct(wr) + '</b> of those rounds vs a <b>' + pct(base) + '</b> baseline on this map &amp; side (descriptive).';
    if (p1) s += ' Top caster: <b>' + escapeHtml(p1.name) + '</b> (' + num(H.p[0][1]) + ' casts).';
    if (H.n < 8) s += ' <i>Small sample — treat as a lead, not a tendency.</i>';
    return s;
  }

  // ════════════════════════════════════════════════════════════════════════
  // OPERATOR PROFILER TAB
  // ════════════════════════════════════════════════════════════════════════
  function renderOperator() {
    const ti = S.team, mi = S.map, sd = S.side;
    const team = D.teams[ti];
    const map = D.maps[mi];
    const T = D.op.team[ti] || { k: 0, ok: 0, ph: [0, 0, 0, 0, 0], hold: [], ag: [], killHolders: [], killAgents: [], rh: 0, rw: 0, maps: {} };
    const H = D.op.heat[ti + '|' + mi + '|' + sd] || { n: 0, ph: [0, 0, 0, 0, 0], c: [], rh: 0, rw: 0 };
    const den = getDen(ti, mi, sd);

    // KPIs
    const opShare = T.k ? T.ok / T.k : 0;
    const mapKills = (T.maps[mi] && T.maps[mi].k) || 0;
    const per100 = den[0] ? 100 * H.n / den[0] : 0;
    const holdRate = den[0] ? H.rh / den[0] : 0;
    const holdWin = H.rh ? H.rw / H.rh : 0;
    const base = den[0] ? den[1] / den[0] : 0;
    const topHolder = T.hold && T.hold[0] ? D.players[T.hold[0][0]] : null;
    const topAg = T.ag && T.ag[0] ? D.agents[T.ag[0][0]] : null;
    $('#opKpis').innerHTML =
      kpi(num(H.n), 'operator kills', 'map + side · team total ' + num(T.ok) + ' (' + pct(opShare, 1) + ' of kills)', '') +
      kpi(per100.toFixed(1), 'op kills / 100 rounds', den[0] + ' rounds on this map &amp; side', '') +
      kpi(pct(holdRate), 'rounds holding an operator', H.rh + ' of ' + den[0] + ' rounds · win ' + pct(holdWin) + ' vs ' + pct(base), '') +
      kpi(escapeHtml(topHolder ? topHolder.name : '—'), 'top holder (team)', (T.hold && T.hold[0] ? T.hold[0][1] : 0) + ' rounds · all maps', 'txt') +
      kpi(escapeHtml(topAg ? topAg.name : '—'), 'agent on the operator', (T.ag && T.ag[0] ? T.ag[0][1] : 0) + ' rounds · all maps', 'txt');

    // map chips
    $('#opMapChips').innerHTML = '<span class="chip map">' + escapeHtml(map.name) + '</span>' +
      '<span class="chip side ' + sd + '">' + sideWord(sd) + '</span><span class="chip">' + escapeHtml(team.name) + ' · Operator</span>';
    $('#opMapNote').innerHTML = '<span>Operator kill positions · 400-unit grid · 8-connected clusters</span>';

    // canvas + clusters
    const clusters = clusterCells(H.c || []).slice(0, 4).map((c) => [c.cid, c.n, 0, 0, 0, 0]);
    drawCanvas('opCanvas', mi, H.c || [], { heat: true, aim: false, labels: S.layers.labels, spots: true, hotspots: clusters });
    attachHover('opCanvas');

    // top angles cards
    const total = H.n || 0;
    $('#opSpotCount').textContent = total ? total + ' kills' : '';
    $('#opSpots').innerHTML = clusters.length ? clusters.map((h, i) => {
      const call = calloutOfCell(map, h[0]);
      return '<div class="hotcard"><div class="hc-t">' + (i + 1) + ' · ' + escapeHtml(call) + '</div>' +
        '<div class="hc-v">' + (total ? pct(h[1] / total) : '0%') + '</div>' +
        '<div class="hc-s">' + h[1] + ' kills' + (total ? ' · ' + (h[1] / total * 100).toFixed(0) + '% of op kills' : '') + '</div></div>';
    }).join('') : '<div class="empty">No Operator kills in this filter.</div>';

    // left: phase bars
    const labels = D.meta.op_phases;
    const ph = H.ph || [0, 0, 0, 0, 0];
    const max = Math.max(1, ...ph);
    const phTot = ph.reduce((a, b) => a + b, 0) || 1;
    let peak = 0; ph.forEach((v, i) => { if (v > ph[peak]) peak = i; });
    $('#opPhaseCount').textContent = H.n ? H.n + ' kills' : '';
    $('#opPhaseBars').innerHTML = ph.map((v, i) =>
      '<div class="pbar' + (i === peak ? ' peak' : '') + '"><div class="pv">' + v + '</div>' +
      '<div class="pb" style="height:' + Math.max(3, Math.round(v / max * 100)) + '%"></div>' +
      '<div class="pl">' + labels[i] + '</div></div>').join('');

    const holderMax = T.hold && T.hold[0] ? T.hold[0][1] : 1;
    $('#opHolders').innerHTML = (T.hold || []).slice(0, 6).map((p) => {
      const pl = D.players[p[0]];
      return '<div class="mrow"><span class="mk">' + escapeHtml(pl ? pl.name : '—') + '</span>' +
        '<span class="mb"><i style="width:' + Math.round(p[1] / holderMax * 100) + '%"></i></span><span class="mv">' + p[1] + ' rds</span></div>';
    }).join('') || '<div class="empty">—</div>';
    const agMax = T.ag && T.ag[0] ? T.ag[0][1] : 1;
    $('#opAgents').innerHTML = (T.ag || []).slice(0, 6).map((a) => {
      const ag = D.agents[a[0]];
      return '<div class="mrow"><img src="' + imgSrc(ag ? ag.icon : '') + '" alt=""><span class="mk">' + escapeHtml(ag ? ag.name : '—') + '</span>' +
        '<span class="mb"><i style="width:' + Math.round(a[1] / agMax * 100) + '%"></i></span><span class="mv">' + a[1] + ' rds</span></div>';
    }).join('') || '<div class="empty">—</div>';

    // right: report
    const peakLabel = labels[peak];
    const topKillHolder = T.killHolders && T.killHolders[0] ? D.players[T.killHolders[0][0]] : null;
    const topKillAg = T.killAgents && T.killAgents[0] ? D.agents[T.killAgents[0][0]] : null;
    let s = '<b>' + escapeHtml(team.name) + '</b> on <b>' + escapeHtml(map.name) + '</b> ' + sideWord(sd);
    s += ': <b>' + num(H.n) + '</b> Operator kills (' + per100.toFixed(1) + ' per 100 rounds; team-wide ' + num(T.ok) + ' = ' + pct(opShare, 1) + ' of kills). ';
    s += 'They hold an Operator at round start in <b>' + H.rh + ' of ' + den[0] + '</b> rounds (<b>' + pct(holdRate) + '</b>), winning ' + pct(holdWin) + ' of them vs a ' + pct(base) + ' baseline. ';
    s += 'Kill timing peaks in <b>' + peakLabel + '</b> (' + pct(ph[peak] / phTot) + '). ';
    if (topKillHolder) s += 'Top Operator killer: <b>' + escapeHtml(topKillHolder.name) + '</b>' + (topKillAg ? ' on ' + escapeHtml(topKillAg.name) : '') + ' (' + T.killHolders[0][1] + ' kills). ';
    if (H.rh < 5 || H.n < 5) s += '<i>Small sample for this map &amp; side — widen to another map.</i>';

    // all-maps table
    const mapRows = D.maps.map((m, i) => {
      const h = D.op.heat[ti + '|' + i + '|' + sd] || { n: 0, rh: 0 };
      const d = getDen(ti, i, sd);
      if (!d[0]) return null;
      return { i, name: m.name, r: d[0], hold: d[0] ? h.rh / d[0] : 0, n: h.n, per: d[0] ? 100 * h.n / d[0] : 0 };
    }).filter(Boolean).sort((a, b) => b.r - a.r).map((x) =>
      '<tr class="click' + (x.i === mi ? ' cur' : '') + '" data-mi="' + x.i + '"><td>' + escapeHtml(x.name) + '</td>' +
        '<td>' + x.r + '</td><td>' + pct(x.hold) + '</td>' +
        '<td>' + x.n + '</td><td>' + x.per.toFixed(1) + '</td></tr>').join('');

    $('#opReport').innerHTML =
      '<div class="readout"><div class="ro-h">Operator readout</div>' + s + '</div>' +
      '<div class="sectitle">All maps — ' + sideWord(sd) + '</div>' +
      '<div class="optable-wrap"><table class="optable"><thead><tr><th>Map</th><th>Rounds</th><th>Hold %</th><th>Op K</th><th>K/100r</th></tr></thead><tbody>' + mapRows + '</tbody></table></div>' +
      '<div class="notes">Possession = Operator in a player\u2019s inventory at the end of freeze time (round action start), read from the GRID full-state snapshot. Kills = kill events attributed to the <code>operator</code> weapon. Team-wide holder/agent split uses all maps &amp; both sides.</div>';
    $$('#opReport .optable tr.click').forEach((tr) => tr.addEventListener('click', () => {
      S.map = +tr.dataset.mi; autoPickUtil(); renderActive();
    }));
  }

  function kpi(v, label, sub, cls) {
    return '<div class="kpi"><div class="kn' + (cls === 'txt' ? ' ktxt' : '') + '"' + (cls === 'txt' ? ' style="font-size:18px"' : '') + '>' + v + '</div>' +
      '<div class="kl">' + label + '</div><div class="ks">' + sub + '</div></div>';
  }

  // ════════════════════════════════════════════════════════════════════════
  // ANTI-STRAT TAB
  // ════════════════════════════════════════════════════════════════════════
  const COUNTERS = {
    trapwire: 'Break the wire before the hit: probe the choke with Sova Shock Bolt / Raze Boom Bot, or clear contact after a flash. Do not walk through the door dry — the wire reveals and tethers the first body.',
    alarmbot: 'The bot dies to one bullet and has a short trigger range. Spot it from an off-angle or deny the corner with a molly; do not let it tag the first player in.',
    trademark: 'Trigger it from max range or walk past after a flash. Chamber can recall it — expect the anchor to re-hold the angle with the rifle.',
    'sonic-sensor': 'It triggers on sound only. Walk (shift) past the edge of range or destroy it before someone runs through.',
    razorvine: 'It stops bodies, not utility. Clear or split around with Shock Dart / molly, or use the seconds it is down to take space on the other site.',
    shear: 'Vision-blocking placed wall: treat it like a smoke — clear with recon or walk the side the wall does not cover.',
    'barrier-mesh': 'Breakable wall: rifle it down or play a fast collapse on the other side before it re-forms.',
    'barrier-orb': 'Shoot it out (first hits break the orb) or wait it out and re-hit the same site; it buys Sage time, not space.',
    'cyber-cage': 'The cage lasts a few seconds. Step through with a flash for the swing, or wait one beat and re-peek — don\u2019t line up on the smoke edge.',
    spycam: 'Shoot the camera on entry or break line of sight. After first contact, expect a tracking dart on the exposed lane.',
    'arc-rose': 'It blinds anyone who looks at it. Entry player can look away first; clear it from an angle before the swing.',
    stars: 'Astra stars are placed early and visible on the minimap pulse. Play the gap between star zones; force her to spend the star (smoke/stun) before committing.',
    turret: 'The turret covers a ~90° cone. Enter from an off-angle, or destroy it with one bullet before crossing the default main.',
    wingman: 'Shoot the Wingman before it reaches the Spike or the downed body — one bullet ends it.',
    '_default': 'Play around the spot: clear with Shock / Boom Bot or a flash before committing bodies through the default lane.',
  };
  function counterFor(ab) { return COUNTERS[ab] || COUNTERS._default; }

  function renderAntiStrat() {
    const ti = S.team, mi = S.map, sd = S.side;
    const team = D.teams[ti], map = D.maps[mi];
    $('#asCtx').textContent = team.name + ' · ' + map.name + ' · ' + sideWord(sd);
    const den = getDen(ti, mi, sd);

    const recs = (IX.heatByTeamMapSide[ti + '|' + mi + '|' + sd] || []).filter((r) => r.H.n >= 3 && r.H.r >= 2);
    const place = recs.filter((r) => D.utils[r.ui].cat === 'Placeable').sort((a, b) => (b.H.r - a.H.r) || (b.H.n - a.H.n));
    const others = recs.filter((r) => D.utils[r.ui].cat !== 'Placeable' && D.utils[r.ui].cat !== 'Ultimate').sort((a, b) => (b.H.r - a.H.r));
    const picks = place.concat(others).slice(0, 3);

    $('#asCards').innerHTML = picks.map((rec, i) => {
      const u = D.utils[rec.ui], H = rec.H;
      const top = H.h && H.h[0];
      const topCall = top ? calloutOfCell(map, top[0]) : '—';
      const share = top ? top[1] / H.n : 0;
      const cover = den[0] ? H.r / den[0] : 0;
      const wr = H.r ? H.w / H.r : 0;
      return '<div class="ascard"><img src="' + imgSrc(agentIconFile(u.a)) + '" alt="">' +
        '<div><div class="ac-h"><span class="ac-t">' + escapeHtml(u.aName) + ' · ' + escapeHtml(u.name) + '</span>' +
        '<span class="catTag cat-' + u.cat + '">' + u.cat + '</span>' +
        '<span class="ac-sub">appears in ' + H.r + '/' + den[0] + ' rounds (' + pct(cover) + ') · ' + H.s + ' series</span></div>' +
        '<div class="ac-stats">' +
        '<span class="acs">#1 spot<b>' + escapeHtml(topCall) + '</b></span>' +
        '<span class="acs">spot share<b>' + pct(share) + '</b></span>' +
        '<span class="acs">median cast<b>~' + (top ? top[3] : 0) + 's</b></span>' +
        '<span class="acs">win when cast<b>' + pct(wr) + '</b></span>' +
        '</div>' +
        '<div class="ac-play"><b>Playbook:</b> ' + escapeHtml(counterFor(u.ab)) + '</div>' +
        '</div></div>';
    }).join('') || '<div class="empty">Not enough rounds for this team · map · side.</div>';

    // pressure test for top pick
    if (picks.length) {
      const rec = picks[0]; const u = D.utils[rec.ui]; const H = rec.H;
      const wr = H.r ? H.w / H.r : 0; const base = den[0] ? den[1] / den[0] : 0;
      const diff = wr - base;
      const w1 = Math.round(wr * 100), w2 = Math.round(base * 100);
      $('#asPressure').innerHTML =
        '<div class="prow"><span class="pt">' + escapeHtml(u.name) + ' cast in the round</span>' +
        '<span class="pb2"><i style="width:' + w1 + '%;background:linear-gradient(90deg,var(--cyan),var(--gold))"></i></span>' +
        '<span class="pv2">' + pct(wr) + ' · n=' + H.r + ' rds</span></div>' +
        '<div class="prow"><span class="pt">' + escapeHtml(team.name) + ' baseline</span>' +
        '<span class="pb2"><i style="width:' + w2 + '%;background:rgba(255,255,255,.28)"></i></span>' +
        '<span class="pv2">' + pct(base) + ' · n=' + den[0] + ' rds</span></div>' +
        '<div class="muted small">' + (diff >= 0 ? '+' : '') + (diff * 100).toFixed(1) + ' pts when ' + escapeHtml(u.name) + ' is cast — descriptive only: good utility is often cast in rounds that were already winnable, and good teams deploy it more.</div>';
    } else {
      $('#asPressure').innerHTML = '<div class="empty">—</div>';
    }

    // ban priority
    const ban = D.ban[ti + '|' + sd] || {};
    const rows = [];
    for (const agIdx in ban) {
      const v = ban[agIdx];
      const [wr, ww, or, ow] = v;
      if (or < 3) continue;
      const withW = ww / wr, withoutW = or ? ow / or : 0;
      rows.push({ agIdx: +agIdx, wr, ww, or, ow, withW, withoutW, delta: withW - withoutW });
    }
    rows.sort((a, b) => b.delta - a.delta);
    const top = rows.slice(0, 8);
    $('#asBanCtx').textContent = team.name + ' · ' + sideWord(sd);
    $('#asBan').innerHTML = top.length ? '<table class="bantable"><thead><tr><th>Agent</th><th>n (with)</th><th>Win % with</th><th>Win % without</th><th>Δ</th></tr></thead><tbody>' +
      top.map((r) => {
        const ag = D.agents[r.agIdx];
        const dcls = r.delta > 0.02 ? 'pos' : (r.delta < -0.02 ? 'neg' : 'zero');
        return '<tr><td><span class="ag"><img src="' + imgSrc(ag ? ag.icon : '') + '" alt="">' + escapeHtml(ag ? ag.name : r.agIdx) + '</span></td>' +
          '<td>' + r.wr + '</td><td>' + pct(r.withW) + '</td><td>' + pct(r.withoutW) + ' <span class="muted">(n=' + r.or + ')</span></td>' +
          '<td class="' + dcls + '">' + (r.delta >= 0 ? '+' : '') + (r.delta * 100).toFixed(0) + ' pts</td></tr>';
      }).join('') + '</tbody></table>' : '<div class="empty">No composition split available for this team &amp; side.</div>';

    // operator threat
    const T = D.op.team[ti] || { k: 0, ok: 0, hold: [], rh: 0 };
    const trounds = team.rounds || 1;
    const opShare = T.k ? T.ok / T.k : 0;
    const holder = T.hold && T.hold[0] ? D.players[T.hold[0][0]] : null;
    const hag = T.ag && T.ag[0] ? D.agents[T.ag[0][0]] : null;
    $('#asOp').innerHTML = '<div class="asopcard">' +
      '<span class="acs">Operator kills<b>' + num(T.ok) + '</b>' + pct(opShare, 1) + ' of kills</span>' +
      '<span class="acs">Held at round start<b>' + T.rh + ' rds</b>' + pct(T.rh / trounds) + ' of rounds</span>' +
      '<span class="acs">Main holder<b>' + escapeHtml(holder ? holder.name : '—') + '</b>' + (hag ? escapeHtml(hag.name) : '') + '</span>' +
      '</div>';
  }

  // ════════════════════════════════════════════════════════════════════════
  // SELF-SCOUT TAB
  // ════════════════════════════════════════════════════════════════════════
  function renderSelfScout() {
    const ti = D.teams.findIndex((t) => t.name === S.ss);
    if (ti < 0) return;
    const team = D.teams[ti];
    const recs = IX.heatByTeam[ti] || [];
    let wsum = 0, wr = 0, tells = 0;
    const cand = [];
    for (const r of recs) {
      const H = r.H;
      if (H.n < 4 || H.r < 3 || !H.h || !H.h.length) continue;
      const share = H.h[0][1] / H.n;
      wsum += share * H.r; wr += H.r;
      if (share >= 0.5 && H.r >= 4) tells++;
      cand.push({ r, share, score: share * Math.sqrt(H.r) });
    }
    const pred = wr ? wsum / wr : 0;
    cand.sort((a, b) => b.score - a.score);

    $('#ssCtx').textContent = team.name + ' · ' + team.series + ' series · ' + team.games + ' games · ' + team.rounds + ' rounds · ' +
      (team.events || []).join(' / ');
    $('#ssKpis').innerHTML =
      kpi(num(team.casts), 'utility casts', num(team.series) + ' series · ' + num(team.games) + ' maps') +
      kpi(pct(pred), 'predictability index', 'round-weighted #1-spot share across every map/side/utility') +
      kpi(tells, 'repeated tells', '≥50% of casts in one spot, on ≥4 rounds') +
      kpi(num(recs.length), 'team × map × side × utility cells', 'each computed from GRID event data') +
      kpi((team.events || []).length, 'events covered', team.events && team.events[0] ? team.events[0].split(' - ')[0] : '');

    const top = cand.slice(0, 12);
    $('#ssTellCount').textContent = top.length + ' shown';
    $('#ssTells').innerHTML = top.map((c) => {
      const r = c.r, H = r.H, u = D.utils[r.ui], map = D.maps[r.mi];
      const call = calloutOfCell(map, H.h[0][0]);
      return '<div class="tell"><i class="tbar"></i><div><div class="tt">' + escapeHtml(u.aName) + ' · ' + escapeHtml(u.name) + ' — ' + escapeHtml(map.name) + ' ' + sideWord(r.sd) + '</div>' +
        '<div class="tm">' + escapeHtml(call) + ' · ' + H.h[0][1] + '/' + H.n + ' casts · ' + H.h[0][2] + ' rounds · ~' + H.h[0][3] + 's · ' + H.s + ' series</div></div>' +
        '<div class="tv">' + pct(c.share) + '<small>in #1 spot</small></div></div>';
    }).join('') || '<div class="empty">Not enough data for this team.</div>';

    // side notes: what to change + operator self-scout
    const T = D.op.team[ti] || { k: 0, ok: 0, rh: 0, rw: 0, hold: [], ag: [], killHolders: [], killAgents: [] };
    const changes = top.slice(0, 4).map((c) => {
      const r = c.r, H = r.H, u = D.utils[r.ui], map = D.maps[r.mi];
      const call = calloutOfCell(map, H.h[0][0]);
      const second = H.h[1] ? calloutOfCell(map, H.h[1][0]) : null;
      return '<div class="ssnote"><b>' + escapeHtml(map.name) + ' ' + sideWord(r.sd) + ' · ' + escapeHtml(u.name) + ' — ' + pct(c.share) + ' at ' + escapeHtml(call) + '.</b> ' +
        (c.share >= 0.5 ? 'This is a read an opponent can pre-aim. ' : 'Concentrated; prepare a second default. ') +
        (second ? 'Your #2 spot is ' + escapeHtml(second) + ' (' + pct(H.h[1][1] / H.n) + '). ' : 'Add a second anchor spot. ') +
        'If a prep round finds the spot paid, rotate at least one cast per half.</div>';
    }).join('');
    const opShare = T.k ? T.ok / T.k : 0;
    const holder = T.hold && T.hold[0] ? D.players[T.hold[0][0]] : null;
    const hag = T.ag && T.ag[0] ? D.agents[T.ag[0][0]] : null;
    $('#ssSide').innerHTML =
      '<div class="panelhead"><span>What to change</span><span class="count">from your top tells</span></div>' +
      '<div class="ssside ssnotes">' + (changes || '<div class="empty">—</div>') + '</div>' +
      '<div class="panelhead sub"><span>Operator self-scout</span></div>' +
      '<div class="ssside"><div class="asopcard">' +
      '<span class="acs">Operator kills<b>' + num(T.ok) + '</b>' + pct(opShare, 1) + ' of kills</span>' +
      '<span class="acs">Held at round start<b>' + T.rh + ' rds</b>' + pct(T.rh / (team.rounds || 1)) + ' of rounds · win ' + (T.rh ? pct(T.rw / T.rh) : '—') + '</span>' +
      '<span class="acs">Top holder<b>' + escapeHtml(holder ? holder.name : '—') + '</b>' + (hag ? escapeHtml(hag.name) : '') + '</span>' +
      '</div></div>';
  }

  // ════════════════════════════════════════════════════════════════════════
  // METHOD TAB
  // ════════════════════════════════════════════════════════════════════════
  function renderMethod() {
    const ds = D.meta.dataset;
    $('#mValid').textContent = num(ds.games_valid) + ' of ' + num(ds.games_total) + ' games · ' + num(ds.rounds_valid) + ' rounds';
    const stats = [
      ['series', num(ds.series_total)], ['games (valid)', num(ds.games_valid) + ' / ' + num(ds.games_total)],
      ['rounds', num(ds.rounds_valid)], ['ability casts', (ds.casts / 1e6).toFixed(2) + 'M'],
      ['kills', num(ds.kills)], ['with Operator', num(ds.operator_kills)],
      ['rounds with Op held', num(ds.op_possessions)], ['teams', ds.teams],
      ['maps', ds.maps], ['events', ds.events], ['patches', ds.patches], ['utilities', ds.utilities],
      ['agents', ds.agents], ['players', num(ds.players)],
    ];
    $('#methodStats').innerHTML = stats.map((s) => '<div class="mstat ev"><div class="mn">' + s[1] + '</div><div class="ml">' + s[0] + '</div></div>').join('');
    const q = D.meta.quality || {};
    const qt = Object.keys(q).map((k) => k + ' ' + num(q[k])).join(' · ');
    $('#pipeSteps').innerHTML =
      '<span class="pstep"><b>01</b> extract · GRID feeds + supplement (' + num(ds.series_total) + ' series, 1713 files)</span>' +
      '<span class="pstep"><b>02</b> aggregate · ' + num(ds.groups) + ' heat groups, ' + num(ds.hotspot_clusters) + ' hotspots</span>' +
      '<span class="pstep"><b>03</b> render · single.html (' + qt + ')</span>' +
      '<span class="pstep"><b>04</b> evidence · report + pitch deck + demo video</span>';
    const L = window.__VANTAGE_LINKS__ || {};
    const link = (label, url, hint) => '<a href="' + (url || '#') + '" target="_blank" rel="noopener">' + label + '<span>' + (hint || '↗') + '</span></a>';
    $('#methodLinks').innerHTML =
      link('GitHub repository — code, tests, benchmark', L.repo || '#', 'repo') +
      link('Methodology & Strategy Report (PDF)', L.report || '#', 'PDF') +
      link('Pitch deck (10 slides)', L.deck || '#', 'PDF') +
      link('Demo video (≤3 min)', L.video || '#', 'VIDEO') +
      link('AI workflow showcase', L.ai || '#', 'MD');
  }

  // ════════════════════════════════════════════════════════════════════════
  // Boot
  // ════════════════════════════════════════════════════════════════════════
  async function init() {
    D = await loadData();
    buildIndexes();
    // default team: first Cloud9 opponent in VCT Americas (G2 Esports) by name
    let ti = D.teams.findIndex((t) => t.name === 'G2 Esports');
    if (ti < 0) ti = 0;
    S.team = ti;
    S.map = Math.max(0, D.maps.findIndex((m) => m.id === 'haven'));
    S.side = 'd';
    setupControls();
    autoPickUtil();
    updateFilterLabels();
    renderActive();
    // preload map images for smoothness
    D.maps.forEach((m) => getImg(m.img));
    window.__vantageReady = true;
    window.__vantage = { D, S, IX, renderActive, switchTab };
  }

  init().catch((e) => {
    console.error(e);
    document.body.insertAdjacentHTML('beforeend', '<div style="padding:30px;color:#ff6b7d">Failed to load VANTAGE data: ' + escapeHtml(e.message) + '</div>');
    window.__vantageError = String(e && e.stack || e);
  });
})();
