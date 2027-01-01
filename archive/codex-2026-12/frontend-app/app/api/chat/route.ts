const maxBytes = 32 * 1024

function problem(detail: string, status: number) {
  return Response.json({ detail }, { status, headers: { "Cache-Control": "no-store" } })
}

export async function POST(request: Request) {
  const contentType = request.headers.get("content-type")?.split(";", 1)[0].trim().toLowerCase()
  if (contentType !== "application/json" || !request.body) {
    return problem("Send your question as JSON.", 415)
  }

  const reader = request.body.getReader()
  const body = new Uint8Array(maxBytes)
  let size = 0
  try {
    while (true) {
      const { done, value } = await reader.read()
      if (done) break
      if (size + value.byteLength > maxBytes) {
        void reader.cancel().catch(() => {})
        return problem("Question request is too large.", 413)
      }
      body.set(value, size)
      size += value.byteLength
    }
  } catch {
    return problem("Unable to read the question.", 400)
  } finally {
    reader.releaseLock()
  }

  try {
    const backend = process.env.BACKEND_URL ?? "http://127.0.0.1:9000"
    const response = await fetch(new URL("/api/chat", backend), {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: body.subarray(0, size),
      signal: AbortSignal.any([request.signal, AbortSignal.timeout(5000)]),
      cache: "no-store",
    })
    const headers = new Headers({ "Content-Type": "application/json", "Cache-Control": "no-store" })
    const requestId = response.headers.get("x-request-id")
    if (requestId) headers.set("x-request-id", requestId)
    return new Response(response.body, { status: response.status, headers })
  } catch {
    return problem("The knowledge service is unavailable. Try again shortly.", 502)
  }
}
