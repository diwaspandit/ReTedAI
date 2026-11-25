import { authorizationHeaders, proxyResponse, serviceFetch } from "@/lib/services";

export async function GET(request: Request) {
  return proxyResponse(await serviceFetch("case", "/engineers", { headers: authorizationHeaders(request) }));
}