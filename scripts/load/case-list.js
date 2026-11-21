import http from "k6/http";
import { check } from "k6";

export const options = {
  discardResponseBodies: true,
  scenarios: {
    case_list: {
      executor: "constant-vus",
      vus: Number(__ENV.VUS || 10),
      duration: __ENV.DURATION || "8m",
      gracefulStop: "15s",
    },
  },
  thresholds: {
    checks: ["rate>0.99"],
    http_req_failed: ["rate<0.01"],
  },
};

export function setup() {
  const baseUrl = (__ENV.BASE_URL || "").replace(/\/$/, "");
  const accessToken = __ENV.ACCESS_TOKEN || "";

  if (!baseUrl) {
    throw new Error("BASE_URL is required");
  }
  if (!accessToken) {
    throw new Error("ACCESS_TOKEN is required");
  }

  return {
    url: `${baseUrl}/api/cases`,
    params: {
      headers: { Authorization: `Bearer ${accessToken}` },
      tags: { target_service: "case" },
    },
  };
}

export default function (test) {
  const response = http.get(test.url, test.params);

  check(response, {
    "case list returned HTTP 200": (result) => result.status === 200,
  });
}
