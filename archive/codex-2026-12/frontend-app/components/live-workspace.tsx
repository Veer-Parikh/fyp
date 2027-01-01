"use client"

import { useEffect, useState } from "react"
import { Copy, Pause, Play, Radio, Square } from "lucide-react"
import { workspaceApi as api, WorkspaceError } from "@/lib/workspace-api"

type Packet = {
  id: number; timestamp: number; source: string; destination: string; protocol: string; length: number
  source_port: number | null; destination_port: number | null; reset: boolean; retransmit: boolean; dns_code: number | null
}
type Traffic = {
  status: "waiting" | "receiving" | "stale" | "finished"; mode: "live" | "demo" | null; expires: number
  window: { packets: number; bytes: number; resets: number; retransmissions: number; dns_errors: number; dropped: number }
  timeline: { second: number; packets: number }[]
  protocols: { protocol: string; packets: number }[]
  top_senders: { address: string; bytes: number }[]
  sample_count: number
  packets: Packet[]
}
type Snapshot = Traffic | { status: "idle" }
const labels = { idle: "Ready to pair", waiting: "Waiting for collector", receiving: "Receiving", stale: "No recent data", finished: "Collector stopped" }
const trafficOptions = ["TCP", "UDP", "DNS", "ICMP", "ICMPv6", "Other IP"]

function bytes(value: number) {
  if (value < 1024) return value + " B"
  if (value < 1048576) return (value / 1024).toFixed(1) + " KiB"
  return (value / 1048576).toFixed(1) + " MiB"
}

function address(ip: string, port: number | null) {
  if (port === null) return ip
  return (ip.includes(":") ? "[" + ip + "]" : ip) + ":" + port
}

function packetSignal(packet: Packet) {
  if (packet.dns_code) return "DNS error (" + packet.dns_code + ")"
  if (packet.reset) return "TCP reset"
  if (packet.retransmit) return "Retransmission"
  return "—"
}

export function LiveWorkspace() {
  const [snapshot, setSnapshot] = useState<Snapshot>({ status: "idle" })
  const [frozen, setFrozen] = useState<Traffic | null>(null)
  const [captureKey, setCaptureKey] = useState("")
  const [enrollment, setEnrollment] = useState("")
  const [error, setError] = useState("")
  const [note, setNote] = useState("")
  const [busy, setBusy] = useState(false)
  const [revision, setRevision] = useState(0)
  const [protocol, setProtocol] = useState("")
  const [filter, setFilter] = useState("")

  useEffect(() => {
    const controller = new AbortController()
    let timer: ReturnType<typeof setTimeout>
    let active = false
    async function refresh() {
      try {
        const data = await api<Snapshot>("live/snapshot", { signal: controller.signal })
        if (controller.signal.aborted) return
        setSnapshot(data)
        if (data.status !== "waiting") setCaptureKey("")
        active = data.status !== "idle"
        if (active) timer = setTimeout(refresh, 1000)
      } catch (cause) {
        if (controller.signal.aborted || cause instanceof WorkspaceError && cause.status === 401) return
        setError("The live feed is temporarily unavailable.")
        if (active) timer = setTimeout(refresh, 2500)
      }
    }
    void refresh()
    return () => { controller.abort(); clearTimeout(timer) }
  }, [revision])

  async function control(action: "start" | "stop") {
    setError("")
    setNote("")
    setBusy(true)
    try {
      if (action === "start") {
        await api("sessions", { method: "POST", headers: { "X-Enrollment-Key": enrollment } })
        setEnrollment("")
        const result = await api<{ key: string }>("live/start", { method: "POST" })
        setCaptureKey(result.key)
      } else {
        await api("live/stop", { method: "POST" })
        setSnapshot({ status: "idle" })
        setCaptureKey("")
        setFrozen(null)
      }
      setRevision(value => value + 1)
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "The capture session could not be updated.")
    } finally {
      setBusy(false)
    }
  }

  async function copyKey() {
    try {
      await navigator.clipboard.writeText(captureKey)
      setNote("Capture key copied.")
    } catch {
      setNote("Select and copy the capture key.")
    }
  }

  const traffic = frozen ?? (snapshot.status !== "idle" ? snapshot : null)
  const peak = Math.max(1, ...(traffic?.timeline.map(bucket => bucket.packets) ?? []))
  const needle = filter.trim().toLowerCase()
  const rows = traffic?.packets.filter(row => (!protocol || row.protocol === protocol) &&
    (!needle || [address(row.source, row.source_port), address(row.destination, row.destination_port)].some(value => value.toLowerCase().includes(needle)))) ?? []

  return (
    <div className="live-workspace">
      <section className="panel panel-pad" aria-label="Capture controls">
        <div className="result-heading">
          <div>
            <h2 className="panel-title flex items-center gap-2"><Radio size={20} aria-hidden="true" /> Capture session</h2>
            <p className="quiet" role="status">{labels[snapshot.status]}{snapshot.status !== "idle" && snapshot.mode === "demo" && " · Synthetic preview"}</p>
          </div>
          {snapshot.status === "idle" && !captureKey
            ? <button className="button primary-button" type="button" disabled={busy} onClick={() => void control("start")}>Create capture key</button>
            : <button className="button secondary-button" type="button" disabled={busy} onClick={() => void control("stop")}><Square size={15} aria-hidden="true" /> Stop and clear</button>}
        </div>
        {snapshot.status === "idle" && !captureKey && <details className="quiet mt-3">
          <summary>Workspace enrollment</summary>
          <label className="mt-2 grid max-w-sm gap-1">Enrollment key
            <input className="field" type="password" value={enrollment} onChange={event => setEnrollment(event.target.value)} autoComplete="off" />
          </label>
        </details>}
        {(captureKey || snapshot.status === "idle" || snapshot.status === "waiting") && (
          <div className="live-setup">
            <p className="quiet">On the host, run the collector for the adapter you want to observe. Use the preview to see the dashboard with synthetic traffic.</p>
            <pre>python infra/scripts/live_capture.py --list-interfaces{"\n"}python infra/scripts/live_capture.py --interface ADAPTER_NUMBER{"\n"}python infra/scripts/live_capture.py --demo</pre>
            {captureKey && <div className="flex flex-wrap items-center gap-2">
              <label className="grid min-w-0 flex-1 gap-1 text-xs font-semibold">Capture key
                <input className="field font-mono" aria-label="Capture key" readOnly value={captureKey} onFocus={event => event.target.select()} />
              </label>
              <button className="button secondary-button mt-4" type="button" onClick={() => void copyKey()}><Copy size={15} aria-hidden="true" /> Copy</button>
            </div>}
            {note && <p className="quiet" role="status">{note}</p>}
          </div>
        )}
        {error && <p className="alert-note mt-3" role="alert">{error}</p>}
      </section>

      {traffic && <>
        <div className="live-insights">
          <section className="panel panel-pad" aria-labelledby="timeline-heading">
            <div className="result-heading">
              <div><h2 className="panel-title" id="timeline-heading">Traffic over time</h2><p className="quiet">Received metadata over the last 60 seconds.</p></div>
              <button className="button secondary-button" type="button" onClick={() => setFrozen(frozen ? null : traffic)}>
                {frozen ? <Play size={15} aria-hidden="true" /> : <Pause size={15} aria-hidden="true" />} {frozen ? "Resume view" : "Pause view"}
              </button>
            </div>
            <dl className="result-summary">
              <div><dt>Packets</dt><dd>{traffic.window.packets.toLocaleString()}</dd></div>
              <div><dt>Traffic</dt><dd>{bytes(traffic.window.bytes)}</dd></div>
              <div><dt>Peak per second</dt><dd>{Math.max(0, ...traffic.timeline.map(bucket => bucket.packets))}</dd></div>
            </dl>
            <div className="live-chart" aria-hidden="true">
              {traffic.timeline.map(bucket => <span key={bucket.second} data-empty={bucket.packets === 0} style={{ height: Math.max(2, bucket.packets / peak * 100) + "%" }} title={bucket.packets + " packets"} />)}
            </div>
            <div className="live-chart-labels quiet"><span>60 seconds ago</span><span>{frozen ? "View paused" : "Now"}</span></div>
            {traffic.window.dropped > 0 && <p className="quiet mt-2">Collector buffer dropped {traffic.window.dropped.toLocaleString()} records in this window.</p>}
          </section>
          <section className="panel panel-pad" aria-labelledby="signals-heading">
            <h2 className="panel-title" id="signals-heading">Connectivity signals</h2>
            <dl className="signal-list">
              <div><dt>TCP resets</dt><dd>{traffic.window.resets}</dd></div>
              <div><dt>TCP retransmissions</dt><dd>{traffic.window.retransmissions}</dd></div>
              <div><dt>DNS error responses</dt><dd>{traffic.window.dns_errors}</dd></div>
            </dl>
            <p className="quiet mt-2">Use these counters to investigate closed connections, packet loss, or failed lookups.</p>
          </section>
          <section className="panel panel-pad">
            <h2 className="panel-title">Protocol mix</h2>
            {traffic.protocols.length === 0 && <p className="quiet">No packet metadata in this window.</p>}
            <dl className="signal-list">
              {traffic.protocols.map(item => <div key={item.protocol}><dt>{item.protocol}</dt><dd>{item.packets.toLocaleString()}</dd></div>)}
            </dl>
          </section>
          <section className="panel panel-pad">
            <h2 className="panel-title">Top senders</h2>
            <p className="quiet">By bytes in the latest {traffic.sample_count} sampled packets.</p>
            <dl className="signal-list">
              {traffic.top_senders.map(item => <div key={item.address}><dt className="font-mono">{item.address}</dt><dd>{bytes(item.bytes)}</dd></div>)}
            </dl>
          </section>
        </div>
        <section className="panel panel-pad" aria-labelledby="packets-heading">
          <div className="result-heading">
            <div><h2 className="panel-title" id="packets-heading">Packet feed</h2><p className="quiet">Up to 120 most recent packets, newest first.</p></div>
            <div className="live-filters">
              <input type="search" className="field" aria-label="Filter by address or port" placeholder="Address or port" value={filter} onChange={event => setFilter(event.target.value)} />
              <select className="field" aria-label="Filter by protocol" value={protocol} onChange={event => setProtocol(event.target.value)}>
                <option value="">All protocols</option>
                {trafficOptions.map(item => <option value={item} key={item}>{item}</option>)}
              </select>
            </div>
          </div>
          <div className="live-table-wrap" tabIndex={0} aria-label="Packet table, scroll for more columns">
            <table className="live-table">
              <thead><tr><th>Time</th><th>Source</th><th>Destination</th><th>Protocol</th><th>Bytes</th><th>Signal</th></tr></thead>
              <tbody>{rows.map(packet => (
                <tr key={packet.id}>
                  <td>{new Date(packet.timestamp * 1000).toLocaleTimeString()}</td>
                  <td className="font-mono">{address(packet.source, packet.source_port)}</td>
                  <td className="font-mono">{address(packet.destination, packet.destination_port)}</td>
                  <td>{packet.protocol}</td><td>{packet.length}</td><td>{packetSignal(packet)}</td>
                </tr>
              ))}</tbody>
            </table>
          </div>
          {rows.length === 0 && <p className="quiet mt-2">No packets match this view.</p>}
        </section>
      </>}
    </div>
  )
}
