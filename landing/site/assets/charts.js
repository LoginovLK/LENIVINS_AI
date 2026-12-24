import { formatNumber, formatPercent } from './model.js?v=20261224r';

const SVG_NS = 'http://www.w3.org/2000/svg';

function svgEl(name, attrs = {}, text) {
  const node = document.createElementNS(SVG_NS, name);
  for (const [key, value] of Object.entries(attrs)) {
    if (value === null || value === undefined) continue;
    node.setAttribute(key, String(value));
  }
  if (text !== undefined) node.textContent = text;
  return node;
}

function measure(container, fallback, min = 280) {
  const measured = Math.round(container.clientWidth || fallback);
  return Math.max(min, measured);
}

function createSvg(width, height, label, animate = true) {
  return svgEl('svg', {
    class: animate ? 'chart-svg chart-svg--animated' : 'chart-svg',
    viewBox: `0 0 ${width} ${height}`,
    width,
    height,
    role: 'img',
    'aria-label': label,
  });
}

function appendFlowFacts(svg, months, activeId, padL, padR, plotW) {
  const band = plotW / 3;
  const barW = Math.max(22, Math.min(64, band * 0.42));

  const baselineA = 196;
  const topA = 34;
  const maxWarm = 200;
  const baselineB = 372;
  const topB = 254;
  const maxHot = 20;

  const warmScale = (value) => ((baselineA - topA) * value) / maxWarm;
  const hotY = (value) => baselineB - ((baselineB - topB) * value) / maxHot;

  svg.append(
    svgEl('line', {
      class: 'chart-axis',
      x1: padL,
      y1: baselineA,
      x2: padL + plotW,
      y2: baselineA,
    }),
    svgEl('line', {
      class: 'chart-axis',
      x1: padL,
      y1: baselineB,
      x2: padL + plotW,
      y2: baselineB,
    }),
    svgEl('text', { class: 'chart-title', x: padL, y: 18 }, 'Тёплые контакты в день'),
    svgEl('text', { class: 'chart-title', x: padL, y: 240 }, 'Горячие заявки в день'),
  );

  for (const tick of [0, 100, 200]) {
    const y = baselineA - warmScale(tick);
    if (tick > 0) {
      svg.append(
        svgEl('line', {
          class: 'chart-grid',
          x1: padL,
          y1: y,
          x2: padL + plotW,
          y2: y,
        }),
      );
    }
    svg.append(svgEl('text', { class: 'chart-tick', x: padL - 8, y: y + 4, 'text-anchor': 'end' }, String(tick)));
  }

  for (const tick of [0, 10, 20]) {
    const y = hotY(tick);
    if (tick > 0) {
      svg.append(
        svgEl('line', {
          class: 'chart-grid',
          x1: padL,
          y1: y,
          x2: padL + plotW,
          y2: y,
        }),
      );
    }
    svg.append(svgEl('text', { class: 'chart-tick', x: padL - 8, y: y + 4, 'text-anchor': 'end' }, String(tick)));
  }

  const points = [];

  months.forEach((month, index) => {
    const cx = padL + band * (index + 0.5);
    const isActive = month.id === activeId;
    const barH = warmScale(month.warm);

    svg.append(
      svgEl('rect', {
        class: isActive ? 'chart-bar chart-bar--active' : 'chart-bar',
        x: cx - barW / 2,
        y: baselineA - barH,
        width: barW,
        height: barH,
        rx: 1,
      }),
      svgEl('text', { class: 'chart-value', x: cx, y: baselineA - barH - 9, 'text-anchor': 'middle' }, formatNumber(month.warm)),
    );

    const y = hotY(month.hot);
    points.push({ cx, y, month, isActive });

    svg.append(
      svgEl('text', { class: 'chart-value', x: cx, y: y - 13, 'text-anchor': 'middle' }, String(month.hot)),
    );

    svg.append(
      svgEl(
        'text',
        {
          class: isActive ? 'chart-month chart-month--active' : 'chart-month',
          x: cx,
          y: 398,
          'text-anchor': 'middle',
        },
        month.label,
      ),
    );
  });

  svg.append(
    svgEl('path', {
      class: 'chart-line',
      pathLength: 1,
      d: points.map((point, index) => `${index === 0 ? 'M' : 'L'} ${point.cx} ${point.y}`).join(' '),
    }),
  );

  points.forEach((point) => {
    svg.append(
      svgEl('circle', {
        class: point.isActive ? 'chart-point chart-point--active' : 'chart-point',
        cx: point.cx,
        cy: point.y,
        r: point.isActive ? 7 : 5,
      }),
    );
  });
}

export function renderFlowChart(container, { months, activeId, animate = true }) {
  const width = measure(container, 640);
  const padL = width < 420 ? 38 : 44;
  const padR = 14;
  const plotW = width - padL - padR;
  const height = 420;

  const activeMonth = months.find((month) => month.id === activeId) ?? months[0];
  const label = [
    'Динамика потока по месяцам.',
    `Тёплые контакты в день: ${months.map((m) => `${m.label} ${m.warm}`).join(', ')}.`,
    `Горячие заявки в день: ${months.map((m) => `${m.label} ${m.hot}`).join(', ')}.`,
    `Активный месяц: ${activeMonth.label}.`,
  ].join(' ');

  const svg = createSvg(width, height, label, animate);
  appendFlowFacts(svg, months, activeId, padL, padR, plotW);
  container.replaceChildren(svg);
}

export function renderFunnelChart(container, { funnel, animate = true }) {
  const width = measure(container, 600);
  const scaleW = Math.max(130, width - 96);
  const rowH = 88;
  const height = rowH * funnel.stages.length + 8;

  const stagesText = funnel.stages
    .map((stage) => `${stage.label}: ${stage.value} из 100`)
    .join('; ');
  const label = `Воронка, ${funnel.label.toLowerCase()}, из 100 контактов. ${stagesText}.`;

  const svg = createSvg(width, height, label, animate);
  const lastIndex = funnel.stages.length - 1;

  funnel.stages.forEach((stage, index) => {
    const y = index * rowH;
    const barW = (scaleW * stage.value) / 100;

    svg.append(
      svgEl('text', { class: 'chart-stage', x: 0, y: y + 14 }, stage.label),
      svgEl('rect', {
        class: 'chart-track',
        x: 0,
        y: y + 25,
        width: scaleW,
        height: 24,
        rx: 1,
      }),
      svgEl('rect', {
        class: index === lastIndex ? 'chart-fbar chart-fbar--last' : 'chart-fbar',
        x: 0,
        y: y + 25,
        width: barW,
        height: 24,
        rx: 1,
      }),
      svgEl(
        'text',
        { class: 'chart-value', x: width, y: y + 41, 'text-anchor': 'end' },
        `${stage.value} из 100`,
      ),
    );

    const caption =
      index === 0
        ? 'База: 100 контактов'
        : `${formatPercent(stage.fromPreviousPct)} от предыдущего этапа`;
    svg.append(svgEl('text', { class: 'chart-caption', x: 0, y: y + 68 }, caption));
  });

  container.replaceChildren(svg);
}

export function renderSpeedChart(container, response, { animate = true } = {}) {
  const width = measure(container, 600);
  const rows = [
    { label: 'За 15 минут', value: response.within15Pct, tone: 'accent' },
    { label: 'От 15 минут до 3 рабочих часов', value: response.between15mAnd3hPct, tone: 'ink' },
    { label: 'Позже 3 рабочих часов', value: response.laterPct, tone: 'muted' },
  ];
  const rowH = 58;
  const height = rowH * rows.length + 4;

  const label = [
    'Распределение ответов на сообщения.',
    rows.map((row) => `${row.label}: ${formatPercent(row.value)}`).join('; ') + '.',
    `В пределах 3 рабочих часов отвечают на ${formatPercent(response.within3hPct)} сообщений.`,
  ].join(' ');

  const svg = createSvg(width, height, label, animate);

  rows.forEach((row, index) => {
    const y = index * rowH;
    svg.append(
      svgEl('text', { class: 'chart-stage', x: 0, y: y + 13 }, row.label),
      svgEl(
        'text',
        { class: 'chart-value', x: width, y: y + 13, 'text-anchor': 'end' },
        formatPercent(row.value),
      ),
      svgEl('rect', { class: 'chart-track', x: 0, y: y + 24, width, height: 12, rx: 1 }),
      svgEl('rect', {
        class: `chart-speed-fill chart-speed-fill--${row.tone}`,
        x: 0,
        y: y + 24,
        width: Math.max(2, (width * row.value) / 100),
        height: 12,
        rx: 1,
      }),
    );
  });

  container.replaceChildren(svg);
}
