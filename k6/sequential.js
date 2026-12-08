// One endpoint per run. ENDPOINT=/ok|/sleep/250|/sleep/1000 RATE=10000 DURATION=30s SUMMARY_PATH=out.json
import { slugOf, scenarioFor, hit, submetricThresholds, SUMMARY_TREND_STATS, writeSummary } from './common.js';

const slug = slugOf(__ENV.ENDPOINT || '/ok');
const RATE = parseInt(__ENV.RATE || '10000');
const DURATION = __ENV.DURATION || '30s';

export const options = {
  discardResponseBodies: true,
  summaryTrendStats: SUMMARY_TREND_STATS,
  noConnectionReuse: false,
  scenarios: { [slug]: scenarioFor(slug, RATE, DURATION) },
  thresholds: submetricThresholds([slug]),
};

export function hit_ok() { hit('ok'); }
export function hit_sleep_250() { hit('sleep_250'); }
export function hit_sleep_1000() { hit('sleep_1000'); }

export function handleSummary(data) { return writeSummary(data, [slug]); }
