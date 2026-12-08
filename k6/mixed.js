// Three concurrent scenarios (one per endpoint), RATE_EACH rps each.
import { scenarioFor, hit, submetricThresholds, SUMMARY_TREND_STATS, writeSummary } from './common.js';

const RATE_EACH = parseInt(__ENV.RATE_EACH || '3000');
const DURATION = __ENV.DURATION || '30s';
const slugs = ['ok', 'sleep_250', 'sleep_1000'];

const scenarios = {};
for (const s of slugs) scenarios[s] = scenarioFor(s, RATE_EACH, DURATION);

export const options = {
  discardResponseBodies: true,
  summaryTrendStats: SUMMARY_TREND_STATS,
  scenarios: scenarios,
  thresholds: submetricThresholds(slugs),
};

export function hit_ok() { hit('ok'); }
export function hit_sleep_250() { hit('sleep_250'); }
export function hit_sleep_1000() { hit('sleep_1000'); }

export function handleSummary(data) { return writeSummary(data, slugs); }
