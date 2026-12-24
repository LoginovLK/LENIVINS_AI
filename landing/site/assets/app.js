import {
  MONTHS,
  SLIDER_DEFAULT,
  SLIDER_MAX,
  SLIDER_MIN,
  formatDecimal,
  formatNumber,
  formatPercent,
  formatSignedPercent,
  getFunnel,
  getKpi,
  getResponse,
  getWorkload,
} from './model.js?v=20261224p';
import { renderFlowChart, renderFunnelChart, renderSpeedChart } from './charts.js?v=20261224p';

const state = {
  period: 'august',
  funnel: 'warm',
  managers: SLIDER_DEFAULT,
  recommendationOpen: false,
};

const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)');

const $ = (selector, root = document) => root.querySelector(selector);
const $$ = (selector, root = document) => Array.from(root.querySelectorAll(selector));

const periodButtons = $$('[data-period]');
const funnelButtons = $$('[data-funnel]');
const kpiNodes = {
  warm: $('[data-kpi="warm"]'),
  hot: $('[data-kpi="hot"]'),
  ratio: $('[data-kpi="ratio"]'),
  warmGrowth: $('[data-kpi="warmGrowth"]'),
  hotGrowth: $('[data-kpi="hotGrowth"]'),
  growthSub: $('[data-kpi-growth]'),
  growthNote: $('[data-kpi="growthNote"]'),
};

const flowHost = $('#flow-chart');
const funnelHost = $('#funnel-chart');
const speedHost = $('#speed-chart');

const slider = $('#shift-managers');
const sliderOutput = $('#shift-managers-output');
const calcNodes = {
  load: $('[data-calc="load"]'),
  util: $('[data-calc="util"]'),
  status: $('[data-calc="status"]'),
  balance: $('[data-calc="balance"]'),
  balanceLabel: $('[data-calc="balanceLabel"]'),
  balanceNote: $('[data-calc="balanceNote"]'),
};

const recommendationToggle = $('#recommendation-toggle');
const recommendationPanel = $('#recommendation-panel');
const sectionLinks = $$('[data-section-link]');
const navPrev = $('[data-nav="prev"]');
const navNext = $('[data-nav="next"]');
const navCurrent = $('[data-nav-current]');
const sections = $$('main section[id]');
const summarySection = $('#summary');
let activeSectionIndex = 0;
let pendingReplaySection = null;
let scrollSettleTimer = 0;

function renderPeriod(animate = true) {
  const kpi = getKpi(state.period);
  const shouldAnimate = animate && !reducedMotion.matches;

  periodButtons.forEach((button) => {
    button.setAttribute('aria-pressed', String(button.dataset.period === state.period));
  });

  kpiNodes.warm.textContent = formatNumber(kpi.warm);
  kpiNodes.hot.textContent = formatNumber(kpi.hot);
  kpiNodes.ratio.textContent = formatNumber(kpi.warmPerHot, 1);
  kpiNodes.warmGrowth.textContent = formatSignedPercent(kpi.warmGrowthPct);
  kpiNodes.hotGrowth.textContent = formatSignedPercent(kpi.hotGrowthPct);

  if (kpi.isBase) {
    kpiNodes.growthSub.hidden = true;
    kpiNodes.growthNote.hidden = false;
  } else {
    kpiNodes.growthSub.hidden = false;
    kpiNodes.growthNote.hidden = true;
  }

  if (flowHost) {
    const flowBlock = flowHost.closest('[data-reveal]');
    const flowVisible = !flowBlock || flowBlock.classList.contains('is-visible');
    renderFlowChart(flowHost, {
      months: MONTHS,
      activeId: state.period,
      animate: shouldAnimate && flowVisible,
    });
  }
}

function renderFunnelView(animate = true) {
  const funnel = getFunnel(state.funnel);
  const shouldAnimate = animate && !reducedMotion.matches;

  funnelButtons.forEach((button) => {
    button.setAttribute('aria-pressed', String(button.dataset.funnel === state.funnel));
  });

  const kindLabel = $('[data-funnel-kind]');
  if (kindLabel) kindLabel.textContent = funnel.genitive;

  funnel.stages.forEach((stage) => {
    const valueNode = $(`[data-funnel-value="${stage.id}"]`);
    if (valueNode) valueNode.textContent = formatNumber(stage.value);
    const convNode = $(`[data-funnel-conv="${stage.id}"]`);
    if (convNode) {
      if (stage.fromPreviousPct === null) {
        convNode.textContent = '';
      } else {
        convNode.textContent = `${formatPercent(stage.fromPreviousPct)} от предыдущего этапа`;
      }
    }
  });

  if (funnelHost) {
    renderFunnelChart(funnelHost, { funnel, animate: shouldAnimate });
  }
}

function renderManagers() {
  const result = getWorkload(state.managers);

  sliderOutput.textContent = formatNumber(state.managers);
  slider.setAttribute(
    'aria-valuetext',
    `${state.managers} в смене, ${result.statusLabel.toLowerCase()}, нагрузка ${formatDecimal(result.loadPerManager, 2)} ч на менеджера`,
  );

  calcNodes.load.textContent = formatDecimal(result.loadPerManager, 2);
  calcNodes.util.textContent = formatPercent(result.utilizationPct);
  calcNodes.status.textContent = result.statusLabel;
  calcNodes.status.className = `status status--${result.status}`;

  const hours = Math.abs(result.balanceHours);
  calcNodes.balance.textContent = `${formatNumber(hours, 0)} ч`;
  calcNodes.balanceLabel.textContent = result.isDeficit ? 'Нехватка часов в день' : 'Запас часов в день';
  calcNodes.balanceNote.textContent = result.isDeficit
    ? `Смена закрывает ${formatNumber(result.capacityHours, 0)} ч из ${formatNumber(result.demandHours, 0)} ч.`
    : `Смена закрывает ${formatNumber(result.capacityHours, 0)} ч при потребности ${formatNumber(result.demandHours, 0)} ч.`;
}

function renderSpeed(animate = true) {
  const response = getResponse();
  const shouldAnimate = animate && !reducedMotion.matches;
  if (speedHost) renderSpeedChart(speedHost, response, { animate: shouldAnimate });
}

function setPeriod(periodId) {
  if (state.period === periodId) return;
  state.period = periodId;
  renderPeriod();
}

function setFunnel(kind) {
  if (state.funnel === kind) return;
  state.funnel = kind;
  renderFunnelView();
}

function setManagers(value) {
  const clamped = Math.min(SLIDER_MAX, Math.max(SLIDER_MIN, Math.round(Number(value))));
  state.managers = clamped;
  renderManagers();
}

function setRecommendation(open) {
  state.recommendationOpen = open;
  recommendationPanel.hidden = !open;
  recommendationToggle.setAttribute('aria-expanded', String(open));
  recommendationToggle.textContent = open ? 'Скрыть рекомендацию' : 'Показать рекомендацию';

  if (open) {
    const behavior = reducedMotion.matches ? 'auto' : 'smooth';
    requestAnimationFrame(() => {
      recommendationToggle.scrollIntoView({ behavior, block: 'start' });
    });
  }
}

function setActiveSection(index) {
  if (!sections.length) return;
  const clamped = Math.min(sections.length - 1, Math.max(0, index));
  activeSectionIndex = clamped;
  const activeId = sections[clamped].id;
  sectionLinks.forEach((link) => {
    const active = link.dataset.sectionLink === activeId;
    link.classList.toggle('is-active', active);
    if (active) link.setAttribute('aria-current', 'location');
    else link.removeAttribute('aria-current');
  });
  if (navCurrent) navCurrent.textContent = String(clamped + 1).padStart(2, '0');
  if (navPrev) navPrev.disabled = clamped === 0;
  if (navNext) navNext.disabled = clamped === sections.length - 1;
}

function documentTop(element) {
  let y = 0;
  let node = element;
  while (node) {
    y += node.offsetTop;
    node = node.offsetParent;
  }
  return y;
}

function goToSection(index) {
  const target = sections[Math.min(sections.length - 1, Math.max(0, index))];
  if (!target) return;
  const behavior = reducedMotion.matches ? 'auto' : 'smooth';
  const targetTop = documentTop(target);
  const willScroll = Math.abs(window.scrollY - targetTop) > 2;
  window.scrollTo({ top: targetTop, behavior });
  pendingReplaySection = !reducedMotion.matches && willScroll ? target : null;
  setActiveSection(index);
  if (window.history && typeof window.history.replaceState === 'function') {
    window.history.replaceState(null, '', `#${target.id}`);
  }
}

function updateActiveSection() {
  if (!sections.length) return;
  const root = document.documentElement;
  const atBottom = window.innerHeight + window.scrollY >= root.scrollHeight - 4;
  if (atBottom) {
    setActiveSection(sections.length - 1);
    return;
  }
  const line = window.innerHeight * 0.4;
  let current = 0;
  sections.forEach((section, index) => {
    if (section.getBoundingClientRect().top <= line) current = index;
  });
  setActiveSection(current);
}

function initNavigation() {
  if (!sections.length) return;
  sectionLinks.forEach((link) => {
    link.addEventListener('click', (event) => {
      event.preventDefault();
      const index = sections.findIndex((section) => section.id === link.dataset.sectionLink);
      if (index >= 0) goToSection(index);
    });
  });
  if (navPrev) navPrev.addEventListener('click', () => goToSection(activeSectionIndex - 1));
  if (navNext) navNext.addEventListener('click', () => goToSection(activeSectionIndex + 1));
  let ticking = false;
  window.addEventListener('scroll', () => {
    if (ticking) return;
    ticking = true;
    requestAnimationFrame(() => {
      ticking = false;
      updateActiveSection();
    });
    window.clearTimeout(scrollSettleTimer);
    scrollSettleTimer = window.setTimeout(() => {
      const target = pendingReplaySection;
      pendingReplaySection = null;
      if (target) replaySection(target);
    }, 140);
  }, { passive: true });
  window.addEventListener('resize', updateActiveSection, { passive: true });
  const hashId = window.location.hash.replace('#', '');
  const initialIndex = sections.findIndex((section) => section.id === hashId);
  setActiveSection(initialIndex >= 0 ? initialIndex : 0);
  requestAnimationFrame(updateActiveSection);
}

function initWheelPaging() {
  if (!sections.length) return;
  let locked = false;
  let accumulated = 0;
  let resetTimer = 0;
  const threshold = 36;
  const cooldown = 700;

  window.addEventListener('wheel', (event) => {
    if (event.ctrlKey || reducedMotion.matches) return;
    const rawDelta = event.deltaMode === 1 ? event.deltaY * 16 : event.deltaY;
    if (Math.abs(rawDelta) < 1) return;
    if (locked) {
      event.preventDefault();
      return;
    }
    const direction = rawDelta > 0 ? 1 : -1;
    const current = sections[activeSectionIndex];
    if (!current) return;
    const rect = current.getBoundingClientRect();
    const viewport = window.innerHeight;
    const tall = rect.height > viewport * 0.9;
    if (tall) {
      const atBottom = rect.bottom <= viewport + 4;
      const atTop = rect.top >= -24;
      if (direction > 0 && !atBottom) return;
      if (direction < 0 && !atTop) return;
    }
    event.preventDefault();
    accumulated += rawDelta;
    window.clearTimeout(resetTimer);
    resetTimer = window.setTimeout(() => {
      accumulated = 0;
    }, 180);
    if (Math.abs(accumulated) < threshold) return;
    const target = activeSectionIndex + direction;
    accumulated = 0;
    if (target < 0 || target >= sections.length) return;
    locked = true;
    goToSection(target);
    window.setTimeout(() => {
      locked = false;
    }, cooldown);
  }, { passive: false });
}

function initHeroMotion() {
  if (!summarySection || reducedMotion.matches) return;
  summarySection.classList.add('hero-animated');
  if (!('IntersectionObserver' in window)) return;
  const observer = new IntersectionObserver((entries) => {
    entries.forEach((entry) => {
      if (reducedMotion.matches) return;
      if (entry.isIntersecting) {
        if (!entry.target.classList.contains('hero-animated')) {
          entry.target.classList.add('hero-animated');
        }
      } else {
        entry.target.classList.remove('hero-animated');
      }
    });
  }, { threshold: 0.1 });
  observer.observe(summarySection);
}

function animateChartsIn(section) {
  if (reducedMotion.matches) return;
  $$('.chart-svg', section).forEach((svg) => svg.classList.add('chart-svg--animated'));
}

function resetChartsIn(section) {
  $$('.chart-svg', section).forEach((svg) => svg.classList.remove('chart-svg--animated'));
}

function replaySection(section) {
  if (!section || reducedMotion.matches) return;
  const viewport = window.innerHeight;
  $$('[data-reveal]', section).forEach((target) => {
    const rect = target.getBoundingClientRect();
    if (rect.bottom <= 0 || rect.top >= viewport) return;
    target.classList.remove('is-visible');
    target.classList.add('is-reset');
    resetChartsIn(target);
    void target.offsetWidth;
    target.classList.remove('is-reset');
    target.classList.add('is-visible');
    animateChartsIn(target);
  });
}

function initReveal() {
  const targets = $$('[data-reveal]');
  if (!targets.length) return;
  if (!('IntersectionObserver' in window) || reducedMotion.matches) {
    targets.forEach((target) => target.classList.add('is-visible'));
    return;
  }
  document.documentElement.classList.add('reveal-ready');
  const observer = new IntersectionObserver((entries) => {
    entries.forEach((entry) => {
      if (entry.isIntersecting) {
        entry.target.classList.add('is-visible');
        animateChartsIn(entry.target);
      } else {
        entry.target.classList.remove('is-visible');
        resetChartsIn(entry.target);
      }
    });
  }, { threshold: 0, rootMargin: '0px' });
  targets.forEach((target) => observer.observe(target));
}

function bindEvents() {
  periodButtons.forEach((button) => {
    button.addEventListener('click', () => setPeriod(button.dataset.period));
  });

  funnelButtons.forEach((button) => {
    button.addEventListener('click', () => setFunnel(button.dataset.funnel));
  });

  slider.addEventListener('input', (event) => {
    setManagers(event.target.value);
  });

  recommendationToggle.addEventListener('click', () => {
    setRecommendation(!state.recommendationOpen);
  });
}

function observeResize() {
  if (typeof ResizeObserver !== 'function') {
    window.addEventListener('resize', () => {
      renderPeriod(false);
      renderFunnelView(false);
      renderSpeed(false);
    });
    return;
  }

  const hosts = [flowHost, funnelHost, speedHost].filter(Boolean);
  const widths = new Map();
  let frame = 0;

  const observer = new ResizeObserver((entries) => {
    let changed = false;
    entries.forEach((entry) => {
      const width = Math.round(entry.contentRect.width);
      if (widths.get(entry.target) !== width) {
        widths.set(entry.target, width);
        changed = true;
      }
    });
    if (!changed || frame) return;
    frame = requestAnimationFrame(() => {
      frame = 0;
      renderPeriod(false);
      renderFunnelView(false);
      renderSpeed(false);
    });
  });

  hosts.forEach((host) => observer.observe(host));
}

function init() {
  slider.value = String(state.managers);
  bindEvents();
  renderPeriod(false);
  renderFunnelView(false);
  renderManagers();
  renderSpeed(false);
  observeResize();
  setRecommendation(false);
  initNavigation();
  initWheelPaging();
  initHeroMotion();
  initReveal();
}

init();
