import exec from 'k6/execution';
import lookup from './lookup.js';

export const options = {
  scenarios: {
    announcement_surge: {
      executor: 'ramping-arrival-rate',
      startRate: 1,
      timeUnit: '1s',
      preAllocatedVUs: 50,
      maxVUs: 50,
      gracefulStop: '15s',
      stages: [
        { duration: '30s', target: 1 },
        { duration: '1s', target: 10 },
        { duration: '60s', target: 10 },
        { duration: '60s', target: 1 },
        { duration: '30s', target: 1 },
      ],
    },
  },
  thresholds: {
    http_req_failed: ['rate<=0.01'],
    lookup_errors: ['rate<=0.01'],
    http_req_duration: ['p(95)<=2000'],
    dropped_iterations: ['count==0'],
    'http_req_duration{phase:peak}': ['p(95)<=2000'],
    'http_req_failed{phase:peak}': ['rate<=0.01'],
    'lookup_errors{phase:peak}': ['rate<=0.01'],
  },
};

export default function () {
  const seconds = exec.instance.currentTestRunDuration / 1000;
  let phase;

  if (seconds < 30) phase = 'normal';
  else if (seconds < 31) phase = 'rise';
  else if (seconds < 91) phase = 'peak';
  else if (seconds < 151) phase = 'decline';
  else phase = 'recovery';

  exec.vu.metrics.tags.phase = phase;
  lookup();
}