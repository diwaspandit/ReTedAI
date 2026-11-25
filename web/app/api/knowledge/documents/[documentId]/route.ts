import { authorizationHeaders, proxyResponse, serviceFetch } from "@/lib/services";

type Context = { params: Promise<{ documentId: string }> };

export async function GET(request: Request, { params }: Context) {
  const { documentId } = await params;
  return proxyResponse(
    await serviceFetch("knowledge", `/documents/${encodeURIComponent(documentId)}`, {
      headers: authorizationHeaders(request),
    }),
  );
}
