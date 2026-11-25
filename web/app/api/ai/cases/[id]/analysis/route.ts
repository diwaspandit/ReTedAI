import { proxyResponse, serviceFetch } from "@/lib/services";

type Context = { params: Promise<{ id: string }> };

export async function GET(request: Request, { params }: Context) {
  const { id } = await params;
  const authorization = request.headers.get("authorization");

  try {
    return proxyResponse(await serviceFetch("ai", `/cases/${encodeURIComponent(id)}/analysis`, {
      headers: authorization ? { authorization } : undefined,
    }));
  } catch {
    return Response.json({ detail: "Analysis service is unavailable" }, { status: 503 });
  }
}
