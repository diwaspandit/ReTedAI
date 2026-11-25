import { authorizationHeaders, proxyResponse, serviceFetch } from "@/lib/services";

type Context = { params: Promise<{ id: string }> };

export async function GET(request: Request, { params }: Context) {
  const { id } = await params;
  return proxyResponse(
    await serviceFetch("knowledge", `/cases/${encodeURIComponent(id)}/search`, {
      headers: authorizationHeaders(request),
    }),
  );
}
