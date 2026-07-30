import http from "k6/http";
import { check, group, sleep } from "k6";
import { Rate } from "k6/metrics";

const BASE_URL = __ENV.BASE_URL || "http://localhost:8080";
const API_TOKEN = __ENV.API_TOKEN || "";
const SENTIMENT_PATH = __ENV.SENTIMENT_PATH || "/api/v1/sentiment";
const NER_PATH = __ENV.NER_PATH || "/api/v1/ner";
const RAG_PATH = __ENV.RAG_PATH || "/api/v1/rag/query";

const functionalFailures = new Rate("functional_failures");

export const options = {
  stages: [
    { duration: "30s", target: 1 },
    { duration: "1m", target: 10 },
    { duration: "2m", target: 25 },
    { duration: "2m", target: 50 },
    { duration: "5m", target: 50 },
    { duration: "1m", target: 0 },
  ],
  thresholds: {
    http_req_failed: ["rate<0.01"],
    functional_failures: ["rate<0.01"],
    "http_req_duration{endpoint:nlp}": ["p(95)<2000"],
    "http_req_duration{endpoint:rag}": ["p(95)<6000"],
    checks: ["rate>0.99"],
  },
};

function headers() {
  return {
    Authorization: `Bearer ${API_TOKEN}`,
    "Content-Type": "application/json",
    "X-Test-Run": __ENV.TEST_RUN_ID || `k6-${__VU}`,
  };
}

function assertJsonResponse(response, requiredKey) {
  const ok = check(response, {
    "status is 200": (r) => r.status === 200,
    "content type is JSON": (r) => (r.headers["Content-Type"] || "").includes("application/json"),
    [`body contains ${requiredKey}`]: (r) => {
      try {
        return Object.prototype.hasOwnProperty.call(r.json(), requiredKey);
      } catch (_) {
        return false;
      }
    },
  });
  functionalFailures.add(!ok);
}

export default function () {
  const selector = __ITER % 10;
  if (selector < 4) {
    group("sentiment inference", () => {
      const response = http.post(
        `${BASE_URL}${SENTIMENT_PATH}`,
        JSON.stringify({ text: "Overall produknya oke, but support-nya disappointing." }),
        { headers: headers(), tags: { endpoint: "nlp", operation: "sentiment" }, timeout: "10s" },
      );
      assertJsonResponse(response, "label");
    });
  } else if (selector < 8) {
    group("NER inference", () => {
      const response = http.post(
        `${BASE_URL}${NER_PATH}`,
        JSON.stringify({ text: "Rina bekerja di Infokes Bandung." }),
        { headers: headers(), tags: { endpoint: "nlp", operation: "ner" }, timeout: "10s" },
      );
      assertJsonResponse(response, "entities");
    });
  } else {
    group("RAG query", () => {
      const response = http.post(
        `${BASE_URL}${RAG_PATH}`,
        JSON.stringify({ question: "Berapa lama audit log disimpan?", tenant_id: "tenant-alpha" }),
        { headers: headers(), tags: { endpoint: "rag", operation: "rag_query" }, timeout: "20s" },
      );
      assertJsonResponse(response, "answer");
    });
  }
  sleep(0.2);
}
