import { authorizationHeaders, proxyResponse, serviceFetch } from "@/lib/services";

export async function GET(request: Request) {
  return proxyResponse(await serviceFetch("case", "/cases", { headers: authorizationHeaders(request) }));
}

export async function POST(request: Request) {
  return proxyResponse(
    await serviceFetch("case", "/cases", {
      method: "POST",
      headers: authorizationHeaders(request),
      body: await request.text(),
    }),
  );
}
