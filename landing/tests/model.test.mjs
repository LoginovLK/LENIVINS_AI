import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import {
  MONTHS,
  FLOW_FACTS,
  OUTSOURCE,
  OPERATIONS,
  RESPONSE,
  SLIDER_MIN,
  SLIDER_MAX,
  SLIDER_DEFAULT,
  formatNumber,
  formatDecimal,
  formatPercent,
  formatSignedPercent,
  formatMinutes,
  getMonth,
  getKpi,
  getFunnel,
  getPaymentRatio,
  getWorkload,
  getStaffing,
} from '../site/assets/model.js';

const approx = (actual, expected, tolerance = 1e-6) => {
  assert.ok(
    Math.abs(actual - expected) <= tolerance,
    `expected ${actual} to be within ${tolerance} of ${expected}`,
  );
};

test('данные месяцев соответствуют заданию', () => {
  assert.deepEqual(
    MONTHS.map(({ id, warm, hot }) => ({ id, warm, hot })),
    [
      { id: 'june', warm: 92, hot: 9 },
      { id: 'july', warm: 127, hot: 14 },
      { id: 'august', warm: 176, hot: 18 },
    ],
  );
  assert.equal(getMonth('august').label, 'Август');
  assert.throws(() => getMonth('september'));
});

test('KPI по периодам: поток, отношение и рост к июню', () => {
  const june = getKpi('june');
  assert.equal(june.warm, 92);
  assert.equal(june.hot, 9);
  approx(june.warmPerHot, 92 / 9);
  assert.equal(formatNumber(june.warmPerHot, 1), '10,2');
  assert.equal(june.warmGrowthPct, 0);
  assert.equal(june.hotGrowthPct, 0);
  assert.equal(june.isBase, true);

  const july = getKpi('july');
  assert.equal(july.warm, 127);
  assert.equal(july.hot, 14);
  approx(july.warmPerHot, 127 / 14);
  assert.equal(formatNumber(july.warmPerHot, 1), '9,1');
  assert.equal(july.warmGrowthPct, 38);
  assert.equal(july.hotGrowthPct, 56);
  assert.equal(july.isBase, false);

  const august = getKpi('august');
  assert.equal(august.warm, 176);
  assert.equal(august.hot, 18);
  approx(august.warmPerHot, 176 / 18);
  assert.equal(formatNumber(august.warmPerHot, 1), '9,8');
  assert.equal(august.warmGrowthPct, 91);
  assert.equal(august.hotGrowthPct, 100);
});

test('воронка: этапы и конверсии для тёплых и горячих', () => {
  const warm = getFunnel('warm');
  assert.deepEqual(
    warm.stages.map((stage) => stage.value),
    [64, 18, 7],
  );
  assert.equal(warm.stages[0].fromPreviousPct, null);
  approx(warm.stages[1].fromPreviousPct, (18 / 64) * 100);
  approx(warm.stages[2].fromPreviousPct, (7 / 18) * 100);
  assert.equal(warm.overallPer100, 7);
  assert.equal(warm.genitive, 'тёплых контактов');

  const hot = getFunnel('hot');
  assert.deepEqual(
    hot.stages.map((stage) => stage.value),
    [82, 61, 43],
  );
  approx(hot.stages[1].fromPreviousPct, (61 / 82) * 100);
  approx(hot.stages[2].fromPreviousPct, (43 / 61) * 100);
  assert.equal(hot.overallPer100, 43);
  assert.equal(hot.genitive, 'горячих заявок');
  assert.throws(() => getFunnel('cold'));
});

test('горячая заявка оплачивается примерно в 6,1 раза чаще тёплого контакта', () => {
  const { warmPaid, hotPaid, ratio } = getPaymentRatio();
  assert.equal(warmPaid, 7);
  assert.equal(hotPaid, 43);
  approx(ratio, 43 / 7);
  assert.equal(formatDecimal(ratio, 1), '6,1');
});

test('нагрузка и статус при 6, 7 и 8 менеджерах в смене', () => {
  const six = getWorkload(6);
  assert.equal(six.status, 'deficit');
  assert.equal(six.statusLabel, 'Дефицит');
  assert.equal(six.isDeficit, true);
  assert.equal(six.required, 7);
  assert.equal(six.loadPerManager, 8);
  approx(six.utilizationPct, (8 / 7) * 100);
  assert.equal(six.balanceHours, -6);

  const seven = getWorkload(7);
  assert.equal(seven.status, 'balance');
  assert.equal(seven.statusLabel, 'Баланс');
  assert.equal(seven.isDeficit, false);
  approx(seven.loadPerManager, 48 / 7);
  assert.equal(formatDecimal(seven.loadPerManager, 2), '6,86');
  approx(seven.utilizationPct, (48 / 7 / 7) * 100);
  assert.equal(formatNumber(seven.utilizationPct, 0), '98');
  assert.equal(seven.balanceHours, 1);

  const eight = getWorkload(8);
  assert.equal(eight.status, 'reserve');
  assert.equal(eight.statusLabel, 'Резерв');
  assert.equal(eight.isDeficit, false);
  assert.equal(eight.loadPerManager, 6);
  assert.equal(eight.balanceHours, 8);
});

test('граничные значения слайдера: 4 и 12 менеджеров в смене', () => {
  assert.equal(SLIDER_MIN, 4);
  assert.equal(SLIDER_MAX, 12);
  assert.equal(SLIDER_DEFAULT, 7);

  const low = getWorkload(SLIDER_MIN);
  assert.equal(low.status, 'deficit');
  assert.equal(low.loadPerManager, 12);
  assert.equal(low.balanceHours, -20);

  const high = getWorkload(SLIDER_MAX);
  assert.equal(high.status, 'reserve');
  assert.equal(high.loadPerManager, 4);
  assert.equal(high.balanceHours, 36);

  assert.throws(() => getWorkload(0));
});

test('расчёт штата: потребность 7, базовый штат 10, резерв 12, пик 17 с внешним пулом', () => {
  const staff = getStaffing();
  approx(staff.perShiftRaw, 48 / 7);
  assert.equal(formatDecimal(staff.perShiftRaw, 2), '6,86');
  assert.equal(staff.requiredPerShift, 7);

  approx(staff.baseHeadcountRaw, 9.8);
  assert.equal(staff.baseHeadcount, 10);
  assert.equal(staff.baseRequiredShifts, 49);
  assert.equal(staff.baseWeeklyShifts, 50);

  approx(staff.launchHours, (48 * 420) / 176);
  assert.equal(formatDecimal(staff.launchHours, 1), '114,5');
  approx(staff.launchPerShiftRaw, (48 * 420) / 176 / 7);
  assert.equal(staff.launchPerShift, 17);

  assert.equal(staff.regularDays, 5);
  approx(staff.reserveHeadcountRaw, 12);
  assert.equal(staff.reserveHeadcount, 12);
  assert.equal(staff.ownLaunchOnShift, 12);
  assert.equal(staff.externalLaunchOnShift, 5);
  assert.equal(staff.ownLaunchOnShift + staff.externalLaunchOnShift, staff.launchPerShift);
  assert.ok(staff.ownLaunchOnShift <= staff.reserveHeadcount);

  assert.equal(staff.ownShiftsNormalWeek, 35);
  assert.equal(staff.ownShiftsLaunchWeek, 59);
  assert.equal(staff.reserveCapacityShifts, 72);
  assert.equal(staff.reserveShifts, 13);
  assert.equal(staff.launchExternalShifts, 10);
  assert.equal(staff.weeklyShifts, 69);

  assert.equal(staff.contractorOnShift, 9.2);
  approx(staff.maxWithContractor, 21.2);
  approx(staff.peakHours, (48 * 690) / 176);
  assert.equal(formatDecimal(staff.peakHours, 1), '188,2');
  approx(staff.peakPerShiftRaw, (48 * 690) / 176 / 7);
  assert.equal(staff.peakPerShift, 27);
  assert.equal(staff.peakExtraTemp, 6);
});

test('статические тексты лендинга согласованы с моделью', () => {
  const html = readFileSync(new URL('../site/index.html', import.meta.url), 'utf8');
  const staff = getStaffing();
  assert.match(html, /12 × 6 = 72 смены/);
  assert.match(html, /5 × 7 \+ 2 × 12/);
  assert.match(html, /59 смен/);
  assert.match(html, /13 смен/);
  assert.match(html, /5 человек в смене/);
  assert.match(html, new RegExp(`около ${staff.peakPerShift} человек в смене`));
  assert.match(html, /≈ 6 человек временного пула/);
  assert.match(html, /тёплых контактов/);
  assert.doesNotMatch(html, /Аналитическая записка/);
  assert.doesNotMatch(html, /Все цифры вымышлены/);
  assert.doesNotMatch(html, /rec-hint|rec-caveat/);
  assert.match(html, /class="section-nav"/);
  assert.equal((html.match(/data-section-link=/g) ?? []).length, 6);
  assert.equal((html.match(/data-reveal/g) ?? []).length, 13);
  assert.equal((html.match(/<section[^>]*data-reveal/g) ?? []).length, 0);
  assert.match(html, /data-nav="prev"/);
  assert.match(html, /data-nav="next"/);
  assert.match(html, /<title>NovaSkill: свой отдел продаж вместо аутсорса<\/title>/);
  assert.match(html, /Свой отдел продаж вместо аутсорса/);
  assert.match(html, /Переходить стоит\./);
  assert.doesNotMatch(html, /<dt>Кому<\/dt>|<dt>Подготовлено<\/dt>/);
  assert.doesNotMatch(html, /memo-meta|section-kicker|funnel-summary|speed-facts|rec-summary/);
  assert.match(html, /section--summary hero-animated/);
});

test('данные о потоке, подрядчике и скорости обработки', () => {
  assert.equal(FLOW_FACTS.eveningSharePct, 64);
  assert.equal(FLOW_FACTS.eveningWindow, '18:30–22:30');
  assert.equal(FLOW_FACTS.daysPerWeek, 7);
  assert.equal(FLOW_FACTS.launchDays, 2);
  assert.equal(FLOW_FACTS.launchAvgContacts, 420);
  assert.equal(FLOW_FACTS.launchPeakContacts, 690);
  assert.equal(FLOW_FACTS.launchPeakHot, 86);

  assert.equal(OUTSOURCE.staff, 12);
  assert.equal(OUTSOURCE.averageOnShift, 9.2);
  assert.equal(OUTSOURCE.callAttemptsPerManager, 96);
  assert.equal(OUTSOURCE.messagesPerManager, 118);
  assert.equal(OUTSOURCE.phoneMinutesPerManager, 128);
  assert.equal(OUTSOURCE.activeHoursPerManager, 6.2);

  assert.equal(RESPONSE.medianMinutes, 520);
  assert.equal(formatMinutes(RESPONSE.medianMinutes), '8 ч 40 мин');
  assert.equal(RESPONSE.within15Pct, 6);
  assert.equal(RESPONSE.within3hPct, 34);
  assert.equal(RESPONSE.between15mAnd3hPct, 28);
  assert.equal(RESPONSE.within15Pct + RESPONSE.between15mAnd3hPct, RESPONSE.within3hPct);
  assert.equal(RESPONSE.laterPct, 66);
  assert.equal(RESPONSE.automationFirstPct, 65);
  assert.equal(OPERATIONS.demandHoursPerDay, 48);
  assert.equal(OPERATIONS.capacityPerManagerHours, 7);
});

test('форматирование чисел в русской локали', () => {
  assert.equal(formatNumber(92, 0), '92');
  assert.equal(formatNumber(4200, 0), '4\u00a0200');
  assert.equal(formatNumber(9.778, 1), '9,8');
  assert.equal(formatNumber(6.857142, 2), '6,86');
  assert.equal(formatDecimal(8, 2), '8');
  assert.equal(formatDecimal(6.857142, 2), '6,86');
  assert.equal(formatDecimal(11.5, 2), '11,5');
  assert.equal(formatPercent(98), '98%');
  assert.equal(formatPercent(97.959, 0), '98%');
  assert.equal(formatSignedPercent(38), '+38%');
  assert.equal(formatSignedPercent(100), '+100%');
  assert.equal(formatSignedPercent(0), '0%');
  assert.equal(formatSignedPercent(-6), '−6%');
  assert.equal(formatMinutes(520), '8 ч 40 мин');
  assert.equal(formatMinutes(420), '7 ч');
  assert.equal(formatMinutes(45), '45 мин');
  assert.equal(formatNumber(Number.NaN), '—');
});
