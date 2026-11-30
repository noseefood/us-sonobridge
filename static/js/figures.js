// Interactive versions of paper Fig. 1 (refinement step by step) and Fig. 5 (one view, switch methods).
const ASSET_V = '3a6225adf832';
const reduceMotion = matchMedia('(prefers-reduced-motion: reduce)');

function initBridge(root) {
  const slider = root.querySelector('.bv-range');
  const play = root.querySelector('.bv-play');
  const stacks = [...root.querySelectorAll('.bv-stack')];
  const stepName = root.querySelector('.bv-step-name');
  const names = ['Simulated image X₀', 'Step 1', 'Step 2', 'Step 3', 'Step 4', 'Output'];
  function render(v) {
    const lo = Math.floor(v);
    const f = reduceMotion.matches ? 0 : v - lo;
    for (const stack of stacks) {
      stack.querySelectorAll('img[data-frame]').forEach(img => {
        const k = Number(img.dataset.frame);
        img.style.opacity = k === lo ? 1 : (k === lo + 1 ? f : 0);
      });
    }
    const nearest = Math.round(v);
    stepName.textContent = names[nearest];
    slider.setAttribute('aria-valuetext', names[nearest]);
  }
  slider.addEventListener('input', () => { stop(); render(Number(slider.value)); });
  let raf = null;
  function stop() {
    if (raf !== null) cancelAnimationFrame(raf);
    raf = null;
    play.setAttribute('aria-pressed', 'false');
    play.querySelector('span').textContent = 'Play';
  }
  play.addEventListener('click', () => {
    if (raf !== null) return stop();
    play.setAttribute('aria-pressed', 'true');
    play.querySelector('span').textContent = 'Pause';
    let v = Number(slider.value) >= 5 ? 0 : Number(slider.value);
    let last = performance.now();
    const speed = 5 / 4200; // the whole bridge in about 4 s
    const tick = now => {
      const dt = now - last;
      if (reduceMotion.matches) {
        if (dt < 700) { raf = requestAnimationFrame(tick); return; }
        v = Math.min(5, Math.floor(v) + 1);
      } else v = Math.min(5, v + dt * speed);
      last = now;
      slider.value = v;
      render(v);
      if (v >= 5) return stop();
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(t => { last = t; tick(t); });
  });
  for (const toggle of root.querySelectorAll('input[data-layer]')) {
    toggle.checked = false;
    toggle.addEventListener('change', () => {
      root.querySelectorAll(`img.bv-layer-${toggle.dataset.layer}`).forEach(img => { img.hidden = !toggle.checked; });
    });
  }
  render(Number(slider.value));
}

function initCompare(root, views) {
  const base = 'static/interactive/compare/';
  const viewButtons = root.querySelector('.cv-views');
  const methodButtons = root.querySelector('.cv-methods');
  const main = root.querySelector('.cv-main-img');
  const overlay = root.querySelector('.cv-overlay');
  const shadow = root.querySelector('.cv-shadow');
  const shadowToggle = root.querySelector('.cv-shadow-toggle');
  const name = root.querySelector('.cv-name');
  const labels = root.querySelector('.cv-labels-img');
  const ct = root.querySelector('.cv-ct-img');
  const sim = root.querySelector('.cv-sim-img');
  const ref = root.querySelector('.cv-ref-img');
  const overlayToggle = root.querySelector('.cv-overlay-toggle');
  const entries = views[0].methods.map(m => ({ key: m.toLowerCase(), label: m }));
  let view = views[0], method = entries[0];
  views.forEach((v, i) => {
    const b = document.createElement('button');
    b.type = 'button';
    b.textContent = v.title.replace(' · ', ': ');
    b.dataset.index = i;
    b.setAttribute('aria-pressed', i === 0 ? 'true' : 'false');
    viewButtons.append(b);
  });
  entries.forEach((m, i) => {
    const b = document.createElement('button');
    b.type = 'button';
    b.textContent = m.label;
    b.dataset.key = m.key;
    if (m.key === 'sonobridge') b.classList.add('ours');
    b.setAttribute('aria-pressed', i === 0 ? 'true' : 'false');
    methodButtons.append(b);
  });
  const preload = v => v.methods.forEach(m => { const im = new Image(); im.src = `${base}${v.key}/${m.toLowerCase()}.webp?v=${ASSET_V}`; });
  function show() {
    const dir = `${base}${view.key}/`;
    main.src = `${dir}${method.key}.webp?v=${ASSET_V}`;
    main.alt = `${method.label} output for the ${view.title.toLowerCase()} view`;
    overlay.src = `${dir}labels-overlay.png?v=${ASSET_V}`;
    shadow.src = `${dir}shadow-overlay.png?v=${ASSET_V}`;
    name.textContent = method.label;
    name.classList.toggle('ours', method.key === 'sonobridge');
    labels.src = `${dir}labels.webp?v=${ASSET_V}`;
    ct.src = `${dir}ct.webp?v=${ASSET_V}`;
    sim.src = `${dir}simulated.webp?v=${ASSET_V}`;
    ref.src = `${dir}reference.webp?v=${ASSET_V}`;
    viewButtons.querySelectorAll('button').forEach(b => b.setAttribute('aria-pressed', String(views[b.dataset.index] === view)));
    methodButtons.querySelectorAll('button').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.key === method.key)));
  }
  viewButtons.addEventListener('click', e => {
    const b = e.target.closest('button');
    if (!b) return;
    view = views[b.dataset.index];
    preload(view);
    show();
  });
  methodButtons.addEventListener('click', e => {
    const b = e.target.closest('button');
    if (!b) return;
    method = entries.find(m => m.key === b.dataset.key);
    show();
  });
  root.addEventListener('keydown', e => {
    if (!['ArrowLeft', 'ArrowRight'].includes(e.key) || e.target.closest('input')) return;
    const i = entries.indexOf(method);
    method = entries[(i + (e.key === 'ArrowRight' ? 1 : entries.length - 1)) % entries.length];
    show();
    methodButtons.querySelector(`[data-key="${method.key}"]`).focus({ preventScroll: true });
    e.preventDefault();
  });
  // both layers start hidden, also after a reload that restores checkbox states
  overlayToggle.checked = false;
  shadowToggle.checked = false;
  overlayToggle.addEventListener('change', () => { overlay.hidden = !overlayToggle.checked; });
  shadowToggle.addEventListener('change', () => { shadow.hidden = !shadowToggle.checked; });
  show();
  preload(view);
}

const bridgeRoot = document.getElementById('bridge-viewer');
const compareRoot = document.getElementById('compare-viewer');
if (bridgeRoot) initBridge(bridgeRoot);
if (compareRoot) fetch('static/interactive/manifest.json?v=c8d1b9eab402')
  .then(r => r.json())
  .then(m => initCompare(compareRoot, m.compare))
  .catch(() => compareRoot.classList.add('is-unavailable'));

// "Try it in the demo": select the demo case and focus its control once the page has scrolled there.
for (const link of document.querySelectorAll('[data-demo-case]')) {
  link.addEventListener('click', () => {
    const button = document.querySelector(`[data-case-key="${link.dataset.demoCase}"]`);
    if (button && button.getAttribute('aria-pressed') !== 'true' && !button.disabled) button.click();
    setTimeout(() => document.getElementById(link.dataset.demoFocus)?.focus({ preventScroll: true }), 700);
  });
}
