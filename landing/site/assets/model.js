export const MONTHS = Object.freeze([
  Object.freeze({ id: 'june', label: 'Июнь', warm: 92, hot: 9 }),
  Object.freeze({ id: 'july', label: 'Июль', warm: 127, hot: 14 }),
  Object.freeze({ id: 'august', label: 'Август', warm: 176, hot: 18 }),
]);

export const FLOW_FACTS = Object.freeze({
  eveningSharePct: 64,
  eveningWindow: '18:30–22:30',
  daysPerWeek: 7,
  launchDays: 2,
  launchAvgContacts: 420,
  launchPeakContacts: 690,
  launchPeakHot: 86,
});

export const OUTSOURCE = Object.freeze({
  staff: 12,
  averageOnShift: 9.2,
  callAttemptsPerManager: 96,
  messagesPerManager: 118,
  phoneMinutesPerManager: 128,
  activeHoursPerManager: 6.2,
});

export const FUNNEL = Object.freeze({
  warm: Object.freeze({
    id: 'warm',
    label: 'Тёплые контакты',
    genitive: 'тёплых контактов',
    stages: Object.freeze([
      Object.freeze({ id: 'dialog', label: 'Начали диалог', value: 64 }),
      Object.freeze({ id: 'order', label: 'Оформили заказ или внесли деньги', value: 18 }),
      Object.freeze({ id: 'paid', label: 'Полностью оплатили за 14 дней', value: 7 }),
    ]),
  }),
  hot: Object.freeze({
    id: 'hot',
    label: 'Горячие заявки',
    genitive: 'горячих заявок',
    stages: Object.freeze([
      Object.freeze({ id: 'dialog', label: 'Начали диалог', value: 82 }),
      Object.freeze({ id: 'order', label: 'Оформили заказ или внесли деньги', value: 61 }),
      Object.freeze({ id: 'paid', label: 'Полностью оплатили за 14 дней', value: 43 }),
    ]),
  }),
});

export const RESPONSE = Object.freeze({
  medianMinutes: 520,
  within15Pct: 6,
  within3hPct: 34,
  between15mAnd3hPct: 28,
  laterPct: 66,
  automationFirstPct: 65,
});

export const OPERATIONS = Object.freeze({
  demandHoursPerDay: 48,
  capacityPerManagerHours: 7,
  daysPerWeek: 7,
  baseWorkDays: 5,
  shiftsPerEmployee: 6,
  reserveRate: 0.2,
  launchCyclesPerWeek: 1,
  launchDays: 2,
  launchAvgContacts: 420,
  launchPeakContacts: 690,
  augustWarmContacts: 176,
  minManagersInShift: 4,
  maxManagersInShift: 12,
  defaultManagersInShift: 7,
});

export const SLIDER_MIN = OPERATIONS.minManagersInShift;
export const SLIDER_MAX = OPERATIONS.maxManagersInShift;
export const SLIDER_DEFAULT = OPERATIONS.defaultManagersInShift;

const RU = 'ru-RU';

export function formatNumber(value, decimals = 0) {
  if (!Number.isFinite(value)) return '—';
  const formatter = new Intl.NumberFormat(RU, {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  });
  return formatter.format(Object.is(value, -0) ? 0 : value);
}

export function formatDecimal(value, maxDecimals = 2) {
  if (!Number.isFinite(value)) return '—';
  const factor = 10 ** maxDecimals;
  const rounded = Math.round((value + Number.EPSILON) * factor) / factor;
  const formatter = new Intl.NumberFormat(RU, { maximumFractionDigits: maxDecimals });
  return formatter.format(Object.is(rounded, -0) ? 0 : rounded);
}

export function formatPercent(value, decimals = 0) {
  return `${formatNumber(value, decimals)}%`;
}

export function formatSignedPercent(value, decimals = 0) {
  if (!Number.isFinite(value)) return '—';
  if (value > 0) return `+${formatNumber(value, decimals)}%`;
  if (value < 0) return `−${formatNumber(Math.abs(value), decimals)}%`;
  return `${formatNumber(0, decimals)}%`;
}

export function formatMinutes(totalMinutes) {
  if (!Number.isFinite(totalMinutes) || totalMinutes < 0) return '—';
  const hours = Math.floor(totalMinutes / 60);
  const minutes = Math.round(totalMinutes % 60);
  if (hours === 0) return `${minutes} мин`;
  if (minutes === 0) return `${hours} ч`;
  return `${hours} ч ${minutes} мин`;
}

export function getMonth(monthId) {
  const month = MONTHS.find((item) => item.id === monthId);
  if (!month) throw new Error(`Unknown month: ${monthId}`);
  return month;
}

export function getKpi(monthId) {
  const month = getMonth(monthId);
  const base = MONTHS[0];
  const warmGrowthPct = Math.round(((month.warm - base.warm) / base.warm) * 100);
  const hotGrowthPct = Math.round(((month.hot - base.hot) / base.hot) * 100);
  return {
    month,
    isBase: month.id === base.id,
    warm: month.warm,
    hot: month.hot,
    warmPerHot: month.warm / month.hot,
    warmGrowthPct,
    hotGrowthPct,
  };
}

export function getFunnel(kind = 'warm') {
  const source = FUNNEL[kind];
  if (!source) throw new Error(`Unknown funnel kind: ${kind}`);
  const stages = source.stages.map((stage, index) => ({
    ...stage,
    fromPreviousPct:
      index === 0 ? null : (stage.value / source.stages[index - 1].value) * 100,
    fromStartPct: stage.value,
  }));
  return {
    id: source.id,
    label: source.label,
    genitive: source.genitive,
    stages,
    overallPer100: stages[stages.length - 1].value,
  };
}

export function getPaymentRatio() {
  const warmPaid = FUNNEL.warm.stages[2].value;
  const hotPaid = FUNNEL.hot.stages[2].value;
  return {
    warmPaid,
    hotPaid,
    ratio: hotPaid / warmPaid,
  };
}

export function getWorkload(managers, options = {}) {
  const demandHours = options.demandHours ?? OPERATIONS.demandHoursPerDay;
  const capacityPerManager = options.capacityPerManager ?? OPERATIONS.capacityPerManagerHours;
  if (!Number.isFinite(managers) || managers <= 0) {
    throw new Error(`Managers in shift must be a positive number: ${managers}`);
  }
  const required = Math.ceil(demandHours / capacityPerManager);
  const loadPerManager = demandHours / managers;
  const utilization = loadPerManager / capacityPerManager;
  const balanceHours = managers * capacityPerManager - demandHours;

  let status = 'balance';
  let statusLabel = 'Баланс';
  if (managers < required) {
    status = 'deficit';
    statusLabel = 'Дефицит';
  } else if (managers > required) {
    status = 'reserve';
    statusLabel = 'Резерв';
  }

  return {
    managers,
    required,
    demandHours,
    capacityPerManager,
    loadPerManager,
    capacityHours: managers * capacityPerManager,
    utilizationPct: utilization * 100,
    balanceHours,
    isDeficit: balanceHours < 0,
    status,
    statusLabel,
  };
}

export function getStaffing(options = {}) {
  const demandHours = options.demandHours ?? OPERATIONS.demandHoursPerDay;
  const capacity = options.capacityPerManager ?? OPERATIONS.capacityPerManagerHours;
  const daysPerWeek = options.daysPerWeek ?? OPERATIONS.daysPerWeek;
  const baseWorkDays = options.baseWorkDays ?? OPERATIONS.baseWorkDays;
  const shiftsPerEmployee = options.shiftsPerEmployee ?? OPERATIONS.shiftsPerEmployee;
  const reserveRate = options.reserveRate ?? OPERATIONS.reserveRate;
  const launchDays = options.launchDays ?? OPERATIONS.launchDays;
  const launchContacts = options.launchContacts ?? OPERATIONS.launchAvgContacts;
  const peakContacts = options.peakContacts ?? OPERATIONS.launchPeakContacts;
  const augustWarm = options.augustWarm ?? OPERATIONS.augustWarmContacts;
  const contractorOnShift = options.contractorOnShift ?? OUTSOURCE.averageOnShift;

  const perShiftRaw = demandHours / capacity;
  const requiredPerShift = Math.ceil(perShiftRaw);

  const baseHeadcountRaw = (requiredPerShift * daysPerWeek) / baseWorkDays;
  const baseHeadcount = Math.ceil(baseHeadcountRaw);
  const baseRequiredShifts = requiredPerShift * daysPerWeek;
  const baseWeeklyShifts = baseHeadcount * baseWorkDays;

  const launchHours = (demandHours * launchContacts) / augustWarm;
  const launchPerShiftRaw = launchHours / capacity;
  const launchPerShift = Math.ceil(launchPerShiftRaw);

  const regularDays = daysPerWeek - launchDays;
  const reserveHeadcountRaw = baseHeadcount * (1 + reserveRate);
  const reserveHeadcount = Math.ceil(reserveHeadcountRaw);

  const ownLaunchOnShift = Math.min(reserveHeadcount, launchPerShift);
  const externalLaunchOnShift = Math.max(0, launchPerShift - ownLaunchOnShift);
  const ownShiftsNormalWeek = regularDays * requiredPerShift;
  const ownShiftsLaunchWeek = ownShiftsNormalWeek + launchDays * ownLaunchOnShift;
  const reserveCapacityShifts = reserveHeadcount * shiftsPerEmployee;
  const reserveShifts = reserveCapacityShifts - ownShiftsLaunchWeek;
  const weeklyShifts = ownShiftsLaunchWeek + launchDays * externalLaunchOnShift;
  const launchExternalShifts = launchDays * externalLaunchOnShift;

  const peakHours = (demandHours * peakContacts) / augustWarm;
  const peakPerShiftRaw = peakHours / capacity;
  const peakPerShift = Math.ceil(peakPerShiftRaw);
  const maxWithContractor = reserveHeadcount + contractorOnShift;
  const peakExtraTemp = Math.max(0, Math.ceil(peakPerShift - maxWithContractor));

  return {
    perShiftRaw,
    requiredPerShift,
    baseHeadcountRaw,
    baseHeadcount,
    baseRequiredShifts,
    baseWeeklyShifts,
    launchHours,
    launchPerShiftRaw,
    launchPerShift,
    regularDays,
    reserveHeadcountRaw,
    reserveHeadcount,
    ownLaunchOnShift,
    externalLaunchOnShift,
    ownShiftsNormalWeek,
    ownShiftsLaunchWeek,
    reserveCapacityShifts,
    reserveShifts,
    weeklyShifts,
    launchExternalShifts,
    contractorOnShift,
    maxWithContractor,
    peakHours,
    peakPerShiftRaw,
    peakPerShift,
    peakExtraTemp,
  };
}

export function getFlowFacts() {
  return FLOW_FACTS;
}

export function getResponse() {
  return RESPONSE;
}
