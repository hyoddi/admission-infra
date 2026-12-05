import http from 'k6/http';
import { check } from 'k6';
import { Rate, Counter } from 'k6/metrics';

const lookupErrors = new Rate('lookup_errors');
const cacheHits = new Counter('cache_hits');
const cacheMisses = new Counter('cache_misses');
const cacheBypasses = new Counter('cache_bypasses');
const cacheOff = new Counter('cache_off');

const baseUrl = __ENV.BASE_URL || 'http://127.0.0.1:18081';
const rate = Number(__ENV.RATE || 1);
const duration = __ENV.DURATION || '30s';

export const options = {
  scenarios: {
    lookup: {
      executor: 'constant-arrival-rate',
      rate: rate,
      timeUnit: '1s',
      duration: duration,
      preAllocatedVUs: 50,
      maxVUs: 50,
      gracefulStop: '15s',
    },
  },
  thresholds: {
    http_req_failed: ['rate<=0.01'],
    lookup_errors: ['rate<=0.01'],
    http_req_duration: ['p(95)<=2000'],
    dropped_iterations: ['count==0'],
  },
};

export default function () {
  const n = Math.floor(Math.random() * 1000) + 1;
  const applicationNo = String(20261000 + n);
  const expectedResult = ['accepted', 'rejected', 'waitlisted'][n % 3];

  const response = http.post(
    `${baseUrl}/api/results/lookup`,
    JSON.stringify({
      application_no: applicationNo,
      password: 'TestPass123!',
    }),
    {
      headers: { 'Content-Type': 'application/json' },
      timeout: '10s',
      tags: { name: 'POST results lookup' },
    }
  );

  let body = null;
  try {
    body = response.json();
  } catch (_) {
    // JSON이 아닌 응답도 아래 검증에서 실패로 기록한다.
  }

  const correct = check(response, {
    'HTTP 200': (r) => r.status === 200,
    'correct applicant and result': () =>
      body !== null &&
      body.application_no === applicationNo &&
      body.result === expectedResult &&
      (expectedResult !== 'waitlisted' || body.waitlist_no === n),
  });

  lookupErrors.add(!correct);

  const cache = response.headers['X-Cache'];
  cacheHits.add(cache === 'HIT' ? 1 : 0);
  cacheMisses.add(cache === 'MISS' ? 1 : 0);
  cacheBypasses.add(cache === 'BYPASS' ? 1 : 0);
  cacheOff.add(cache === 'OFF' ? 1 : 0);
}