import { EvidenceWorkspace } from "@/components/evidence-workspace"

export default function SecurityPage() {
  return (
    <div className="page-frame">
      <div className="page-context">Workspace <span aria-hidden="true">/</span> Findings</div>
      <header className="page-heading">
        <h1>Security findings</h1>
        <p>Review saved Nmap service inventories, ZAP alerts and SARIF findings in one workspace.</p>
      </header>
      <EvidenceWorkspace kind="findings" />
    </div>
  )
}
