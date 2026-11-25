import { authorizationHeaders, proxyResponse, serviceFetch } from "@/lib/services";

type Context = { params: Promise<{ id: string }> };

export async function POST(request: Request, { params }: Context) {
  const { id } = await params;
  return proxyResponse(
    await serviceFetch("case", `/cases/${id}/approve`, {
      method: "POST",
      headers: authorizationHeaders(request),
      body: await request.text(),
    }),
  );
}
