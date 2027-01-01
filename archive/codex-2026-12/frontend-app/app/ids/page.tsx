import { EvidenceWorkspace } from "@/components/evidence-workspace"

export default function IdsPage() {
  return (
    <div className="page-frame">
      <div className="page-context">Workspace <span aria-hidden="true">/</span> Intrusion detection</div>
      <header className="page-heading">
        <h1>Intrusion detection</h1>
        <p>Analyze IPv4 and IPv6 TCP flows and see the rule behind each review signal.</p>
      </header>
      <EvidenceWorkspace kind="capture" />
    </div>
  )
}
