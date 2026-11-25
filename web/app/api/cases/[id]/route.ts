import { authorizationHeaders, proxyResponse, serviceFetch } from "@/lib/services";

type Context = { params: Promise<{ id: string }> };

export async function GET(request: Request, { params }: Context) {
  const { id } = await params;
  return proxyResponse(await serviceFetch("case", `/cases/${id}`, { headers: authorizationHeaders(request) }));
}

export async function PATCH(request: Request, { params }: Context) {
  const { id } = await params;
  return proxyResponse(await serviceFetch("case", `/cases/${id}`, {
    method: "PATCH",
    headers: authorizationHeaders(request),
    body: await request.text(),
  }));
}
