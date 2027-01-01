import { LiveWorkspace } from "@/components/live-workspace"

export default function LivePage() {
  return (
    <div className="page-frame">
      <div className="page-context">Workspace <span aria-hidden="true">/</span> Live traffic</div>
      <header className="page-heading">
        <h1>Live packet analysis</h1>
        <p>Watch traffic volume, protocol mix and connectivity signals from a local network adapter.</p>
      </header>
      <LiveWorkspace />
    </div>
  )
}
