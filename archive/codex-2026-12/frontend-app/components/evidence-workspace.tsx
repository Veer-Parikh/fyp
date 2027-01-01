"use client"

import { useEffect, useState, type FormEvent } from "react"
import { Clock3, Download, UploadCloud } from "lucide-react"
import { workspaceApi as api } from "@/lib/workspace-api"

type Kind = "capture" | "findings"
type Job = { id: string; status: string; failure?: string; created?: number }
type Finding = { id: string; rule: string; severity: string; location: string; line: number | null; state: string; description: string; title?: string; remediation?: string }
type Artifact = {
  flows_processed?: number; flagged_flows?: number; packets_analyzed?: number; packets?: number; scoring_version?: string
  predictions?: { label: string; explanation: string; endpoints: { address: string; port: number }[] }[]
  findings?: Finding[]
  source?: string
  services?: { host: string; port: number; protocol: string; service: string; product: string }[]
}

export function EvidenceWorkspace({ kind }: { kind: Kind }) {
  const [file, setFile] = useState<File | null>(null)
  const [key, setKey] = useState("")
  const [job, setJob] = useState<Job | null>(null)
  const [artifact, setArtifact] = useState<Artifact | null>(null)
  const [error, setError] = useState("")
  const [busy, setBusy] = useState(false)
  const [page, setPage] = useState(0)
  const [servicePage, setServicePage] = useState(0)
  const [recent, setRecent] = useState<Job[]>([])

  useEffect(() => {
    const controller = new AbortController()
    void api<Job[]>(`jobs/recent/${kind}`, { signal: controller.signal })
      .then(items => setRecent(items))
      .catch(() => {})
    return () => controller.abort()
  }, [kind])

  const id = job?.id
  useEffect(() => {
    if (!id) return
    const controller = new AbortController()
    let timer: ReturnType<typeof setTimeout>
    async function refresh() {
      try {
        const options = { signal: controller.signal }
        const status = await api<Job>(`jobs/${id}`, options)
        setJob(status)
        setRecent(items => [status, ...items.filter(item => item.id !== status.id)]
          .sort((left, right) => (right.created ?? 0) - (left.created ?? 0)).slice(0, 20))
        if (status.status === "succeeded") setArtifact(await api<Artifact>(`artifacts/${id}`, options))
        if (status.status === "queued" || status.status === "running") timer = setTimeout(refresh, 1000)
      } catch (cause) {
        if (!controller.signal.aborted) setError((cause as Error).message)
      }
    }
    void refresh()
    return () => { controller.abort(); clearTimeout(timer) }
  }, [id])

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!file) return
    setError("")
    setBusy(true)
    try {
      if (file.size > 8 * 1024 * 1024) throw new Error("Choose a file up to 8 MiB.")
      await api("sessions", { method: "POST", headers: { "X-Enrollment-Key": key } })
      setKey("")
      const digest = await crypto.subtle.digest("SHA-256", await file.arrayBuffer())
      const idempotencyKey = Array.from(new Uint8Array(digest), byte => byte.toString(16).padStart(2, "0")).join("")
      const result = await api<{ id: string }>(`jobs/${kind}`, {
        method: "POST", headers: { "Idempotency-Key": idempotencyKey, "Content-Type": "application/octet-stream" }, body: file,
      })
      if (result.id !== id) {
        setArtifact(null)
        setPage(0)
        setServicePage(0)
        setJob({ id: result.id, status: "queued" })
      }
    } catch (cause) {
      setError((cause as Error).message)
    } finally {
      setBusy(false)
    }
  }

  async function triage(finding: Finding, state: string) {
    setError("")
    try {
      const updated = await api<Finding>(`artifacts/${id}/findings/${finding.id}`, {
        method: "PATCH", body: JSON.stringify({ state }),
      })
      setArtifact(current => current && ({ ...current, findings: current.findings?.map(item => item.id === updated.id ? updated : item) }))
    } catch (cause) { setError((cause as Error).message) }
  }

  const capture = kind === "capture"
  const total = artifact?.findings?.length ?? artifact?.predictions?.length ?? 0
  const statusNames: Record<string, string> = { queued: "Queued", running: "Processing", succeeded: "Complete", failed: "Failed" }

  return (
    <>
      <div className="evidence-grid">
        <form onSubmit={submit} className="panel panel-pad grid gap-4">
          <div>
            <h2 className="panel-title">{capture ? "New capture" : "New import"}</h2>
            <p className="quiet">{capture ? "Classic Ethernet PCAP, up to 8 MiB." : "Nmap XML, ZAP JSON/XML, earlier IDS XAI JSON, or SARIF 2.1.0. Up to 8 MiB."}</p>
          </div>
          <label className="file-picker">
            <span className="tool-icon blue"><UploadCloud size={21} aria-hidden="true" /></span>
            <span className="grid min-w-0 gap-1">
              <span className="text-sm font-semibold">{capture ? "PCAP file" : "Analysis report"}</span>
              <input type="file" required aria-label={capture ? "PCAP file" : "Analysis report"} accept={capture ? ".pcap" : ".sarif,.json,.xml"}
                onChange={event => setFile(event.target.files?.[0] ?? null)} />
            </span>
          </label>
          <details className="quiet">
            <summary>Workspace enrollment</summary>
            <label className="mt-2 grid gap-1">
              Enrollment key
              <input className="field" type="password" value={key} onChange={event => setKey(event.target.value)} autoComplete="off" />
            </label>
          </details>
          <button disabled={busy || !file} className="button primary-button w-fit">
            {busy ? "Uploading…" : capture ? "Analyze capture" : "Import report"}
          </button>
        </form>

        <section aria-label="Recent jobs" className="panel panel-pad">
          <h2 className="panel-title">Recent jobs</h2>
          <p className="quiet">{recent.length ? "Select a job to reopen its results." : "Your capture analyses or findings imports will appear here."}</p>
          {recent.length > 0 && <ul className="job-list">
            {recent.map(item => <li key={item.id}>
              <button type="button" className="job-row" disabled={item.id === id}
                onClick={() => { setError(""); setArtifact(null); setPage(0); setServicePage(0); setJob(item) }}>
                <span className="flex items-center gap-2"><Clock3 size={16} aria-hidden="true" />
                  {item.created ? new Date(item.created * 1000).toLocaleString() : item.id.slice(0, 8)}
                </span>
                <span className="status-pill" data-status={item.status}>{statusNames[item.status] ?? item.status}</span>
              </button>
            </li>)}
          </ul>}
        </section>
      </div>

      {(job || error) && <section className="panel panel-pad result-panel" aria-labelledby="result-heading">
        <div className="result-heading">
          <div>
            <h2 className="panel-title" id="result-heading">{capture ? "Capture results" : "Report findings"}</h2>
            {job && <p role="status" className="quiet">Job {job.status}{job.failure && " · " + job.failure.replaceAll("_", " ")}</p>}
          </div>
          {artifact && <a className="button secondary-button" href={"/api/workspace/artifacts/" + id} download={kind + "-" + id + ".json"}>
            <Download size={15} aria-hidden="true" /> Download JSON report
          </a>}
        </div>
        {error && <p role="alert" className="alert-note mt-3">{error}</p>}
        {artifact?.predictions && <>
          <dl className="result-summary">
            <div><dt>Flows</dt><dd>{artifact.flows_processed}</dd></div>
            <div><dt>For review</dt><dd>{artifact.flagged_flows}</dd></div>
            <div><dt>Packets analyzed</dt><dd>{artifact.packets_analyzed} / {artifact.packets}</dd></div>
          </dl>
          <p className="quiet">{artifact.scoring_version}{!artifact.packets_analyzed && " · No supported TCP packets were decoded."}</p>
          <ul aria-label="Analyzed flows" className="result-list">
            {artifact.predictions.slice(page * 20, (page + 1) * 20).map(row => (
              <li key={JSON.stringify(row.endpoints)}>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <p className="font-mono text-xs font-medium">{row.endpoints.map(endpoint => {
                    const address = endpoint.address.includes(":") ? "[" + endpoint.address + "]" : endpoint.address
                    return address + ":" + endpoint.port
                  }).join(" ↔ ")}</p>
                  <span className="status-pill" data-status={row.label}>{row.label === "review" ? "Review" : "No signal"}</span>
                </div>
                <p className="quiet mt-1">{row.explanation}</p>
              </li>
            ))}
          </ul>
        </>}
        {artifact?.findings && <>
          {artifact.source && <p className="quiet mt-3">Source: {({ nmap: "Nmap", zap: "OWASP ZAP", sarif: "SARIF", legacy: "Earlier IDS XAI analysis" } as Record<string, string>)[artifact.source]}</p>}
          <p className="quiet mt-2">{artifact.findings.length} reported {artifact.findings.length === 1 ? "finding" : "findings"}</p>
          <ul className="result-list" aria-label="Imported findings">
            {artifact.findings.slice(page * 20, (page + 1) * 20).map(finding => (
              <li key={finding.id}>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <p className="text-sm font-semibold">{finding.title ?? finding.rule} <span className="status-pill" data-status={finding.severity}>{finding.severity}</span></p>
                  <label className="flex items-center gap-2 text-xs">Review state
                    <select className="field w-auto" value={finding.state} onChange={event => void triage(finding, event.target.value)}>
                      <option value="open">Open</option><option value="in_review">In review</option>
                      <option value="resolved">Resolved</option><option value="dismissed">Dismissed</option>
                    </select>
                  </label>
                </div>
                {finding.location && <p className="mt-1 font-mono text-xs">{finding.location}{finding.line ? ":" + finding.line : ""}</p>}
                <p className="quiet mt-1">{finding.description}</p>
                {finding.remediation && <details className="quiet mt-2"><summary>Remediation guidance</summary><p className="mt-1">{finding.remediation}</p></details>}
              </li>
            ))}
          </ul>
        </>}
        {artifact?.services && artifact.services.length > 0 && (
          <div className="mt-5">
            <h3 className="panel-title">Open services</h3>
            <p className="quiet">{artifact.services.length} reported by Nmap. An open service is an inventory observation.</p>
            <ul className="result-list" aria-label="Open services">
              {artifact.services.slice(servicePage * 20, (servicePage + 1) * 20).map(service => (
                <li key={[service.host, service.protocol, service.port].join("/")}>
                  <p className="font-mono text-sm">{service.host} · {service.port}/{service.protocol}</p>
                  <p className="quiet">{[service.service, service.product].filter(Boolean).join(" · ") || "Service not identified"}</p>
                </li>
              ))}
            </ul>
            {artifact.services.length > 20 && <div className="mt-3 flex items-center gap-3">
              <button type="button" className="button secondary-button" disabled={!servicePage} onClick={() => setServicePage(servicePage - 1)}>Previous</button>
              <span className="quiet">Page {servicePage + 1}</span>
              <button type="button" className="button secondary-button" disabled={(servicePage + 1) * 20 >= artifact.services.length} onClick={() => setServicePage(servicePage + 1)}>Next</button>
            </div>}
          </div>
        )}
        {total > 20 && <div className="mt-3 flex items-center gap-3 text-sm">
          <button className="button secondary-button disabled:opacity-40" disabled={!page} onClick={() => setPage(page - 1)}>Previous</button>
          <span className="quiet">Page {page + 1}</span>
          <button className="button secondary-button disabled:opacity-40" disabled={(page + 1) * 20 >= total} onClick={() => setPage(page + 1)}>Next</button>
        </div>}
      </section>}
    </>
  )
}
