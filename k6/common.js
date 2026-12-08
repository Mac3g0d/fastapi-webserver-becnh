import http from 'k6/http';
import { check } from 'k6';

export const BASE = __ENV.BASE_URL || 'http://127.0.0.1:8000';
export const TIMEOUT = __ENV.HTTP_TIMEOUT || '10s';
const MAX_VUS_CAP = parseInt(__ENV.MAX_VUS || '20000');

export const ENDPOINTS = {
  ok: { path: '/ok', expectedSec: 0.05 },
  sleep_250: { path: '/sleep/250', expectedSec: 0.30 },
  sleep_1000: { path: '/sleep/1000', expectedSec: 1.05 },
};

export function slugOf(path) {
  for (const [slug, e] of Object.entries(ENDPOINTS)) if (e.path === path) return slug;
  throw new Error('unknown ENDPOINT ' + path + ' (use /ok, /sleep/250, /sleep/1000)');
}

// VU sizing: concurrency needed ~= rate * latency; add headroom.
export function vuSizing(slug, rate) {
  const need = rate * ENDPOINTS[slug].expectedSec;
  const maxVUs = Math.min(MAX_VUS_CAP, Math.ceil(need * 1.3) + 100);
  const pre = parseInt(__ENV.PREALLOC_VUS || '0') || Math.min(maxVUs, Math.ceil(need * 1.1) + 50);
  return { preAllocatedVUs: pre, maxVUs: maxVUs };
}

export function scenarioFor(slug, rate, duration) {
  return {
    executor: 'constant-arrival-rate',
    rate: rate,
    timeUnit: '1s',
    duration: duration,
    exec: 'hit_' + slug,
    tags: { endpoint: slug },
    ...vuSizing(slug, rate),
  };
}

http.setResponseCallback(http.expectedStatuses(200));

export function hit(slug) {
  const res = http.get(BASE + ENDPOINTS[slug].path, {
    timeout: TIMEOUT,
    tags: { endpoint: slug },
  });
  check(res, { 'status is 200': (r) => r.status === 200 });
}

// Dummy always-true thresholds force k6 to keep per-scenario sub-metrics in the summary data.
export function submetricThresholds(slugs) {
  const t = {};
  for (const s of slugs) {
    t[`http_req_duration{scenario:${s}}`] = ['max>=0'];
    t[`http_req_failed{scenario:${s}}`] = ['rate>=0'];
    t[`http_reqs{scenario:${s}}`] = ['count>=0'];
    t[`iterations{scenario:${s}}`] = ['count>=0'];
    t[`dropped_iterations{scenario:${s}}`] = ['count>=0'];
  }
  return t;
}

export const SUMMARY_TREND_STATS = ['avg', 'min', 'med', 'max', 'p(90)', 'p(95)', 'p(99)'];

function sub(data, name, slug) {
  const m = data.metrics[`${name}{scenario:${slug}}`];
  return m ? m.values : null;
}

export function buildSummary(data, slugs) {
  const out = {
    test_duration_ms: data.state && data.state.testRunDurationMs,
    vus_max: data.metrics.vus_max ? data.metrics.vus_max.values.max : null,
    endpoints: {},
  };
  for (const s of slugs) {
    const d = sub(data, 'http_req_duration', s) || {};
    const r = sub(data, 'http_reqs', s) || {};
    const f = sub(data, 'http_req_failed', s) || {};
    const it = sub(data, 'iterations', s) || {};
    const dr = sub(data, 'dropped_iterations', s) || {};
    out.endpoints[s] = {
      path: ENDPOINTS[s].path,
      http_reqs: r.count || 0,
      http_reqs_rate: r.rate || 0,
      http_req_failed_rate: f.rate !== undefined ? f.rate : 0,
      http_req_failed_count: f.passes || 0,
      http_req_duration: {
        avg: d.avg, min: d.min, med: d.med, p90: d['p(90)'], p95: d['p(95)'],
        p99: d['p(99)'], max: d.max,
      },
      iterations: it.count || 0,
      iterations_rate: it.rate || 0,
      dropped_iterations: dr.count || 0,
    };
  }
  out.raw = data;
  return out;
}

export function writeSummary(data, slugs) {
  const path = __ENV.SUMMARY_PATH;
  const res = {};
  if (path) res[path] = JSON.stringify(buildSummary(data, slugs), null, 1);
  return res;
}
