// Step through a refinement sequence and compare methods at a fixed probe pose.
const ASSET_V = '3a6225adf832';
const reduceMotion = matchMedia('(prefers-reduced-motion: reduce)');

function whenNear(element, load) {
  if (!('IntersectionObserver' in window)) {
    load();
    return;
  }
  const observer = new IntersectionObserver(entries => {
    if (!entries.some(entry => entry.isIntersecting)) return;
    observer.disconnect();
    load();
  }, {rootMargin:'320px 0px'});
  observer.observe(element);
}

function initBridge(root) {
  const slider = root.querySelector('.bv-range');
  const play = root.querySelector('.bv-play');
  const stacks = [...root.querySelectorAll('.bv-stack')];
  const stepName = root.querySelector('.bv-step-name');
  const names = ['Simulated image X₀', 'Step 1', 'Step 2', 'Step 3', 'Step 4', 'Output'];
  function render(v) {
    const nearest = Math.round(v);
    const lo = reduceMotion.matches ? nearest : Math.floor(v);
    const f = reduceMotion.matches ? 0 : v - lo;
    for (const stack of stacks) {
      stack.querySelectorAll('img[data-frame]').forEach(img => {
        const k = Number(img.dataset.frame);
        img.style.opacity = k === lo ? 1 : (k === lo + 1 ? f : 0);
      });
    }
    if (stepName.textContent !== names[nearest]) stepName.textContent = names[nearest];
    if (slider.getAttribute('aria-valuetext') !== names[nearest]) slider.setAttribute('aria-valuetext', names[nearest]);
  }
  slider.addEventListener('input', () => { stop(); render(Number(slider.value)); });
  slider.addEventListener('keydown', event => {
    if (!['ArrowLeft', 'ArrowDown', 'ArrowRight', 'ArrowUp'].includes(event.key)) return;
    event.preventDefault();
    stop();
    const value = Number(slider.value);
    const next = ['ArrowLeft', 'ArrowDown'].includes(event.key) ? Math.ceil(value) - 1 : Math.floor(value) + 1;
    slider.value = Math.max(0, Math.min(5, next));
    render(Number(slider.value));
  });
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
    slider.value = v;
    render(v);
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
  const viewButtons = root.querySelector('.cv-views');
  const viewPicker = root.querySelector('.cv-view-picker select');
  const methodButtons = root.querySelector('.cv-methods');
  const main = root.querySelector('.cv-main-img');
  const name = root.querySelector('.cv-name');
  const layers = [
    {image:root.querySelector('.cv-overlay'), toggle:root.querySelector('.cv-overlay-toggle'), file:'labels-overlay.png'},
    {image:root.querySelector('.cv-shadow'), toggle:root.querySelector('.cv-shadow-toggle'), file:'shadow-overlay.png'},
  ];
  const entries = views[0].methods.map(m => ({ key: m.toLowerCase(), label: m }));
  let view = views[0], method = entries[0];
  let canPreload = false;
  const asset = file => `static/interactive/compare/${view.key}/${file}?v=${ASSET_V}`;
  viewPicker.replaceChildren(...views.map(v => new Option(v.title.replace('clear acoustic window', 'clear window'), v.key)));
  viewPicker.disabled = false;
  views.forEach((v, i) => {
    const b = document.createElement('button');
    b.type = 'button';
    b.textContent = v.title;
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
  function setImage(image, file) {
    const url = asset(file);
    if (image.getAttribute('src') !== url) image.src = url;
  }
  function updateLayers() {
    for (const {image, toggle, file} of layers) {
      if (toggle.checked) setImage(image, file);
      image.hidden = !(toggle.checked && main.complete && main.naturalWidth && image.complete && image.naturalWidth);
    }
  }
  function showMethod(next) {
    method = next;
    setImage(main, method.key + '.webp');
    main.alt = `${method.label} output for the ${view.title.toLowerCase()} view`;
    name.textContent = method.label;
    name.classList.toggle('ours', method.key === 'sonobridge');
    methodButtons.querySelectorAll('button').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.key === method.key)));
    updateLayers();
  }
  function preloadAlternatives() {
    if (!canPreload || navigator.connection?.saveData) return;
    for (const {key} of entries) {
      if (key === method.key) continue;
      const preview = new Image();
      preview.fetchPriority = 'low';
      preview.src = asset(key + '.webp');
    }
  }
  function showView(next) {
    view = next;
    viewPicker.value = view.key;
    viewButtons.querySelectorAll('button').forEach(b => b.setAttribute('aria-pressed', String(views[b.dataset.index] === view)));
    showMethod(method);
    setImage(root.querySelector('.cv-labels-img'), 'labels.webp');
    setImage(root.querySelector('.cv-ct-img'), 'ct.webp');
    setImage(root.querySelector('.cv-sim-img'), 'simulated.webp');
    setImage(root.querySelector('.cv-ref-img'), 'reference.webp');
    preloadAlternatives();
  }
  viewPicker.addEventListener('change', () => showView(views[viewPicker.selectedIndex]));
  viewButtons.addEventListener('click', e => {
    const b = e.target.closest('button');
    if (b && view !== views[b.dataset.index]) showView(views[b.dataset.index]);
  });
  methodButtons.addEventListener('click', e => {
    const b = e.target.closest('button');
    if (b) showMethod(entries.find(m => m.key === b.dataset.key));
  });
  root.addEventListener('keydown', e => {
    if (!['ArrowLeft', 'ArrowRight'].includes(e.key) || e.altKey || e.ctrlKey || e.metaKey) return;
    const group = e.target === root ? methodButtons : e.target.closest('.cv-views, .cv-methods');
    if (!group) return;
    const buttons = [...group.querySelectorAll('button')];
    const current = e.target.closest('button') || group.querySelector('[aria-pressed="true"]');
    const delta = e.key === 'ArrowRight' ? 1 : -1;
    const next = buttons[(buttons.indexOf(current) + delta + buttons.length) % buttons.length];
    e.preventDefault();
    next.focus({preventScroll:true});
    next.click();
  });
  main.addEventListener('load', updateLayers);
  for (const {image, toggle} of layers) {
    toggle.checked = false;
    toggle.disabled = false;
    toggle.addEventListener('change', updateLayers);
    image.addEventListener('load', updateLayers);
  }
  showView(view);
  whenNear(root, () => {
    canPreload = true;
    preloadAlternatives();
  });
}

const bridgeRoot = document.getElementById('bridge-viewer');
const compareRoot = document.getElementById('compare-viewer');
if (bridgeRoot) initBridge(bridgeRoot);
if (compareRoot) {
  const errorNote = compareRoot.querySelector('.cv-load-error');
  const retry = errorNote.querySelector('button');
  async function loadComparison() {
    errorNote.hidden = true;
    try {
      const response = await fetch('static/interactive/manifest.json?v=c8d1b9eab402');
      if (!response.ok) throw new Error('Comparison manifest unavailable');
      const manifest = await response.json();
      initCompare(compareRoot, manifest.compare);
    } catch {
      errorNote.hidden = false;
    }
  }
  retry.addEventListener('click', loadComparison);
  whenNear(compareRoot.closest('section') || compareRoot, loadComparison);
}

// "Try it in the demo": select the demo case and focus its control once the page has scrolled there.
for (const link of document.querySelectorAll('[data-demo-case]')) {
  link.addEventListener('click', () => {
    const button = document.querySelector(`[data-case-key="${link.dataset.demoCase}"]`);
    if (button && button.getAttribute('aria-pressed') !== 'true' && !button.disabled) button.click();
    setTimeout(() => document.getElementById(link.dataset.demoFocus)?.focus({ preventScroll: true }), 700);
  });
}
