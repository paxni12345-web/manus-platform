// K6 load test: k6: สร้าง task พร้อมกันตามโปรไฟล์
import http from 'k6/http';
import { check, sleep } from 'k6';

export default function () {
  const base = __ENV.IRIS_API_BASE || 'http://localhost:8000';
  const res = http.get(`${base}/healthz`);
  check(res, { 'status is 200': (r) => r.status === 200 });
  sleep(1);
}
