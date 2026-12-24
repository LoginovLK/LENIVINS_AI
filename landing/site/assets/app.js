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
} from './model.js?v=20261224';
import { renderFlowChart, renderFunnelChart, renderSpeedChart } from './charts.js?v=20261224';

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

function renderPeriod() {
  const kpi = getKpi(state.period);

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
    renderFlowChart(flowHost, { months: MONTHS, activeId: state.period });
  }
}

function renderFunnelView() {
  const funnel = getFunnel(state.funnel);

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
    renderFunnelChart(funnelHost, { funnel });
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

function renderSpeed() {
  const response = getResponse();
  if (speedHost) renderSpeedChart(speedHost, response);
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
      recommendationPanel.scrollIntoView({ behavior, block: 'start' });
    });
  }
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
      renderPeriod();
      renderFunnelView();
      renderSpeed();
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
      renderPeriod();
      renderFunnelView();
      renderSpeed();
    });
  });

  hosts.forEach((host) => observer.observe(host));
}

function init() {
  slider.value = String(state.managers);
  bindEvents();
  renderPeriod();
  renderFunnelView();
  renderManagers();
  renderSpeed();
  observeResize();
  setRecommendation(false);
}

init();
