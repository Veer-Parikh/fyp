import { cookies } from "next/headers"
import type { NextRequest } from "next/server"

type Context = { params: Promise<{ path: string[] }> }
const cookieName = "ids_workspace"
const jobId = /^[a-f0-9]{32}$/
const findingId = /^[a-f0-9]{64}$/
const limit = 8 * 1024 * 1024

function error(detail: string, status: number) {
  return Response.json({ detail }, { status, headers: { "Cache-Control": "no-store" } })
}

async function readBody(request: NextRequest, maximum: number) {
  if (!request.body) return new Uint8Array()
  const reader = request.body.getReader()
  const chunks: Uint8Array[] = []
  let length = 0
  try {
    while (true) {
      const { value, done } = await reader.read()
      if (done) break
      length += value.byteLength
      if (length > maximum) {
        void reader.cancel().catch(() => {})
        return null
      }
      chunks.push(value)
    }
  } finally {
    reader.releaseLock()
  }
  const output = new Uint8Array(length)
  let offset = 0
  for (const chunk of chunks) {
    output.set(chunk, offset)
    offset += chunk.byteLength
  }
  return output
}

async function proxy(request: NextRequest, context: Context) {
  const { path } = await context.params
  const [group, value, subresource, item] = path
  const method = request.method
  const enrolling = method === "POST" && path.join("/") === "sessions"
  const submitting = method === "POST" && path.length === 2 && group === "jobs" &&
    ["capture", "findings"].includes(value)
  const reading = method === "GET" && path.length === 2 &&
    ["jobs", "artifacts"].includes(group) && jobId.test(value)
  const listing = method === "GET" && path.length === 3 && group === "jobs" &&
    value === "recent" && ["capture", "findings"].includes(subresource)
  const triage = method === "PATCH" && path.length === 4 && group === "artifacts" &&
    jobId.test(value) && subresource === "findings" && findingId.test(item)
  const live = group === "live" && path.length === 2
  const collector = live && method === "POST" && value === "ingest"
  const liveControl = live && (method === "GET" && value === "snapshot" ||
    method === "POST" && ["start", "stop"].includes(value))
  if (!(enrolling || submitting || reading || listing || triage || collector || liveControl)) return error("Unknown workspace operation.", 404)
  if (method !== "GET" && request.headers.get("sec-fetch-site") === "cross-site") {
    return error("Cross-site requests are denied.", 403)
  }
  const jar = await cookies()
  const token = jar.get(cookieName)?.value
  if (!enrolling && !collector && !token) return error("Create a workspace first.", 401)
  if (enrolling && token) return Response.json({ connected: true })

  const headers = new Headers()
  if (token && !collector) headers.set("Authorization", `Bearer ${token}`)
  if (enrolling) headers.set("X-Enrollment-Key", request.headers.get("x-enrollment-key") ?? "")
  if (submitting) headers.set("Idempotency-Key", request.headers.get("idempotency-key") ?? "")
  if (triage || collector) headers.set("Content-Type", "application/json")
  if (collector) headers.set("X-Capture-Key", request.headers.get("x-capture-key") ?? "")
  try {
    const body = submitting || triage || collector
      ? await readBody(request, triage ? 4096 : collector ? 48 * 1024 : limit) : undefined
    if (body === null) return error("Request is too large.", 413)
    const upstream = await fetch(new URL(`/api/v1/${path.join("/")}`, process.env.BACKEND_URL ?? "http://127.0.0.1:9000"), {
      method, headers, body, cache: "no-store",
      signal: AbortSignal.any([request.signal, AbortSignal.timeout(10000)]),
    })
    if (upstream.status === 401 && token) jar.delete({ name: cookieName, path: "/api/workspace" })
    if (enrolling && upstream.ok) {
      const result = await upstream.json()
      jar.set(cookieName, result.token, {
        httpOnly: true, secure: process.env.IDS_SECURE_COOKIE === "1", sameSite: "strict",
        path: "/api/workspace", maxAge: 30 * 86400,
      })
      return Response.json({ connected: true }, { status: 201, headers: { "Cache-Control": "no-store" } })
    }
    const responseHeaders = new Headers({ "Content-Type": "application/json", "Cache-Control": "no-store" })
    const requestId = upstream.headers.get("x-request-id")
    if (requestId) responseHeaders.set("x-request-id", requestId)
    return new Response(upstream.body, { status: upstream.status, headers: responseHeaders })
  } catch {
    return error("The workspace service is unavailable. Try again shortly.", 502)
  }
}

export { proxy as GET, proxy as POST, proxy as PATCH }
