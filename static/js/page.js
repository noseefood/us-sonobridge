// Load the viewer near the viewport; the overview video loads only on request.
const demo = document.getElementById('interactive');
let demoModule;
function loadDemo() {
  demoModule ??= import('./demo.js?v=24c0df980808').catch(() => {
    demoModule = null;
    document.getElementById('demo-status').textContent = 'The demo could not be loaded. Please reload to try again.';
  });
  return demoModule;
}
if ('IntersectionObserver' in window) {
  const observer = new IntersectionObserver(entries => {
    if (entries.some(entry => entry.isIntersecting)) {
      observer.disconnect();
      loadDemo();
    }
  }, { rootMargin: '64px 0px 220px' });
  const observeViewer = () => observer.observe(demo.querySelector('.viewer-grid'));
  // Let the browser restore the article fragment or scroll position before preloading the viewer.
  if (document.querySelector(':target')?.closest('.project-section') && document.readyState !== 'complete') {
    window.addEventListener('load', () => requestAnimationFrame(observeViewer), { once: true });
  } else observeViewer();
} else loadDemo();
document.querySelectorAll('a[href="#interactive"]').forEach(link => link.addEventListener('click', loadDemo));

function followDemoLink() {
  if (location.hash === '#appearance-controls') loadDemo().then(module => module?.openAppearanceControls());
  if (location.hash === '#interactive') loadDemo().then(module => module?.restoreLinkedCase());
}
let navigationFrame;
function readDemoLocation() {
  cancelAnimationFrame(navigationFrame);
  navigationFrame = requestAnimationFrame(followDemoLink);
}
window.addEventListener('popstate', readDemoLocation);
window.addEventListener('hashchange', readDemoLocation);
document.querySelector('.demo-jump[href="#appearance-controls"]').addEventListener('click', event => {
  if (event.button !== 0 || event.ctrlKey || event.metaKey || event.altKey || event.shiftKey) return;
  event.preventDefault();
  if (location.hash !== '#appearance-controls') history.pushState(history.state, '', '#appearance-controls');
  followDemoLink();
});
followDemoLink();

const dialog = document.getElementById('video-dialog');
const video = document.getElementById('overview-video');
const error = document.getElementById('video-error');
const chapterMenu = document.getElementById('chapter-menu');
const currentChapter = document.getElementById('current-chapter');
const captionTrack = document.getElementById('overview-cues').track;
const captionLine = document.getElementById('overview-caption');
const phoneCaptions = matchMedia('(max-width: 720px)');
function showCaptionAt(time) {
  const cues = captionTrack.cues;
  let cue;
  if (phoneCaptions.matches && captionTrack.mode === 'hidden' && cues?.length) {
    if (video.ended) {
      cue = cues[cues.length - 1];
    } else {
      for (let i = 0; i < cues.length && cues[i].startTime <= time; i++) {
        if (time < cues[i].endTime) {
          cue = cues[i];
          break;
        }
      }
    }
  }
  const text = cue?.text || '';
  if (captionLine.textContent !== text) captionLine.textContent = text;
  if (captionLine.hidden !== !cue) captionLine.hidden = !cue;
}
let captionFrame = null;
function followCaptionFrames() {
  if (captionFrame !== null || video.paused || !dialog.open || !phoneCaptions.matches ||
      captionTrack.mode !== 'hidden' || !video.requestVideoFrameCallback) return;
  captionFrame = video.requestVideoFrameCallback((_, frame) => {
    captionFrame = null;
    showCaptionAt(frame.mediaTime);
    followCaptionFrames();
  });
}
function updateCaptionLine() {
  showCaptionAt(video.currentTime);
  followCaptionFrames();
}
function fitVideoCaptions() {
  if (dialog.open && phoneCaptions.matches && captionTrack.mode === 'disabled') {
    captionTrack.mode = 'hidden';
  }
  updateCaptionLine();
}
captionTrack.addEventListener('cuechange', updateCaptionLine);
document.getElementById('overview-cues').addEventListener('load', updateCaptionLine);
video.addEventListener('playing', updateCaptionLine);
video.addEventListener('seeked', updateCaptionLine);
video.addEventListener('ended', updateCaptionLine);
if (!video.requestVideoFrameCallback) video.addEventListener('timeupdate', updateCaptionLine);
video.textTracks.addEventListener('change', updateCaptionLine);
phoneCaptions.addEventListener('change', fitVideoCaptions);
const compactChapters = matchMedia('(max-width: 720px), (max-height: 820px)');
function fitChapterMenu() {
  chapterMenu.open = !compactChapters.matches;
}
fitChapterMenu();
compactChapters.addEventListener('change', fitChapterMenu);
let videoOpener;
function openOverview(event) {
  videoOpener = event.currentTarget;
  document.dispatchEvent(new Event('sonobridge:pause'));
  if (!video.hasAttribute('src') || video.error) {
    const useSmallVideo = matchMedia('(max-width: 720px)').matches || navigator.connection?.saveData;
    video.poster = video.dataset.poster;
    video.src = useSmallVideo ? video.dataset.mobileSrc : video.dataset.src;
  }
  dialog.showModal();
  fitVideoCaptions();
  document.body.classList.add('video-open');
  error.hidden = true;
  video.play().catch(() => { /* Native controls remain available if play is interrupted. */ });
}
for (const button of document.querySelectorAll('[data-open-overview]')) {
  button.addEventListener('click', openOverview);
}
document.getElementById('close-overview').addEventListener('click', () => dialog.close());
for (const overlay of document.querySelectorAll('dialog')) {
  overlay.addEventListener('click', event => {
    if (event.target !== overlay) return;
    const box = overlay.getBoundingClientRect();
    if (event.clientX < box.left || event.clientX > box.right || event.clientY < box.top || event.clientY > box.bottom) overlay.close();
  });
}
dialog.addEventListener('close', () => {
  video.pause();
  document.body.classList.remove('video-open');
  videoOpener?.focus({ preventScroll: true });
});
video.addEventListener('error', () => { error.hidden = false; });
document.addEventListener('visibilitychange', () => {
  if (document.hidden) video.pause();
});

const chapters = [...dialog.querySelectorAll('[data-time]')];
let selectedChapter = chapters.find(button => button.hasAttribute('aria-current'));
let pendingChapterTime = null;
function updateChapter() {
  const active = chapters.filter(button => Number(button.dataset.time) <= video.currentTime + 0.001).at(-1);
  if (active === selectedChapter) return;
  selectedChapter?.removeAttribute('aria-current');
  active?.setAttribute('aria-current', 'true');
  selectedChapter = active;
  if (active) currentChapter.textContent = active.textContent.trim().replace(' ', ' · ');
}
for (const button of chapters) {
  button.addEventListener('click', () => {
    const time = Number(button.dataset.time);
    if (video.readyState >= HTMLMediaElement.HAVE_METADATA) video.currentTime = time;
    else pendingChapterTime = time;
    updateChapter();
    if (compactChapters.matches) {
      chapterMenu.open = false;
      chapterMenu.querySelector('summary').focus({ preventScroll: true });
    }
    video.play().catch(() => {});
  });
}
video.addEventListener('loadedmetadata', () => {
  if (pendingChapterTime !== null) {
    video.currentTime = pendingChapterTime;
    pendingChapterTime = null;
  }
  updateChapter();
});
video.addEventListener('timeupdate', updateChapter);
video.addEventListener('seeked', updateChapter);

const figureDialog = document.getElementById('figure-dialog');
const figureStage = document.getElementById('figure-stage');
const figureImage = document.getElementById('figure-image');
const figureScale = document.getElementById('figure-scale');
const figureError = document.getElementById('figure-error');
const figureCaptionDetails = document.getElementById('figure-caption-details');
const compactFigure = matchMedia('(max-width: 720px), (max-height: 600px)');
let figureOpener;

compactFigure.addEventListener('change', () => {
  if (figureDialog.open) figureCaptionDetails.open = !compactFigure.matches;
});

function setFigureScale(actualSize, x = 0.5, y = 0.5) {
  figureStage.classList.toggle('actual-size', actualSize);
  figureScale.textContent = actualSize ? 'Fit to view' : 'Actual size';
  figureStage.scrollLeft = actualSize ? figureImage.offsetWidth * x - figureStage.clientWidth / 2 : 0;
  figureStage.scrollTop = actualSize ? figureImage.offsetHeight * y - figureStage.clientHeight / 2 : 0;
}

for (const link of document.querySelectorAll('[data-figure-title]')) {
  link.addEventListener('click', event => {
    if (!figureDialog.showModal || event.button !== 0 || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    figureOpener = link;
    document.dispatchEvent(new Event('sonobridge:pause'));
    document.getElementById('figure-title').textContent = link.dataset.figureTitle;
    const caption = document.getElementById(link.getAttribute('aria-describedby'));
    document.getElementById('figure-caption').replaceChildren(...Array.from(caption.childNodes, node => node.cloneNode(true)));
    figureCaptionDetails.open = !compactFigure.matches;
    figureImage.alt = link.querySelector('img')?.alt || link.dataset.figureAlt;
    figureError.hidden = true;
    figureError.querySelector('a').href = link.href;
    figureStage.hidden = false;
    setFigureScale(false);
    if (figureImage.src !== link.href || !figureImage.naturalWidth) {
      figureStage.setAttribute('aria-busy', 'true');
      figureScale.disabled = true;
      figureImage.src = link.href;
    }
    figureDialog.showModal();
    document.body.classList.add('figure-open');
  });
}
figureImage.addEventListener('load', () => {
  figureStage.removeAttribute('aria-busy');
  figureScale.disabled = false;
});
figureImage.addEventListener('error', () => {
  figureStage.removeAttribute('aria-busy');
  figureStage.hidden = true;
  figureScale.disabled = true;
  figureError.hidden = false;
});
figureScale.addEventListener('click', () => setFigureScale(!figureStage.classList.contains('actual-size')));
figureImage.addEventListener('click', event => {
  const bounds = figureImage.getBoundingClientRect();
  setFigureScale(!figureStage.classList.contains('actual-size'), (event.clientX - bounds.left) / bounds.width, (event.clientY - bounds.top) / bounds.height);
});
figureDialog.addEventListener('close', () => {
  document.body.classList.remove('figure-open');
  figureOpener?.focus({ preventScroll: true });
});
