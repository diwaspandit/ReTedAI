import { authorizationHeaders, proxyResponse, serviceFetch } from "@/lib/services";

export async function GET(request: Request) {
  const searchParams = new URL(request.url).searchParams;
  const query = searchParams.get("q") ?? "";
  const offset = searchParams.get("offset");
  const path = `/search?q=${encodeURIComponent(query)}${offset === null ? "" : `&offset=${encodeURIComponent(offset)}`}`;
  const serviceResponse = await serviceFetch("knowledge", path, { headers: authorizationHeaders(request) });
  const hasMore = serviceResponse.headers.get("X-Has-More");
  const response = await proxyResponse(serviceResponse);
  if (hasMore !== null) response.headers.set("X-Has-More", hasMore);
  return response;
}
