import Link from "next/link"
import { Activity, ArrowRight, BookOpen, FileCode2, Radar, Radio, SquareCheck } from "lucide-react"

const tools = [
  { path: "/ids", icon: Activity, title: "Intrusion detection", detail: "Analyze packet captures and see the signals behind each result.", action: "Analyze a capture", tone: "blue" },
  { path: "/live", icon: Radio, title: "Live traffic", detail: "Watch a local packet feed with protocol, rate and connectivity insights.", action: "Open live analysis", tone: "blue" },
  { path: "/security", icon: SquareCheck, title: "Security findings", detail: "Review saved Nmap, ZAP and SARIF reports and track remediation.", action: "Review findings", tone: "mint" },
  { path: "/assistant", icon: BookOpen, title: "Knowledge assistant", detail: "Ask a defensive security question and open the sources behind the answer.", action: "Ask a question", tone: "violet" },
]

export default function Home() {
  return (
    <div className="page-frame">
      <div className="page-context">Workspace <span aria-hidden="true">/</span> Overview</div>
      <section className="overview-hero">
        <div className="hero-message">
          <h1>Security analysis<br />workspace</h1>
          <p>Investigate network evidence, prioritize findings, and find security guidance backed by sources.</p>
          <Link className="button hero-button" href="/ids">Analyze a capture <ArrowRight size={17} aria-hidden="true" /></Link>
        </div>
        <figure className="flow-map">
          <figcaption>Capture analysis workflow</figcaption>
          <ol>
            <li><FileCode2 size={19} aria-hidden="true" /><span>Packet capture</span></li>
            <li><Radar size={19} aria-hidden="true" /><span>Flow analysis</span></li>
            <li><SquareCheck size={19} aria-hidden="true" /><span>Explainable results</span></li>
          </ol>
        </figure>
      </section>

      <section className="tool-section" aria-labelledby="tools-heading">
        <h2 id="tools-heading">Analysis tools</h2>
        <div className="tool-grid">
          {tools.map(({ path, icon: Icon, title, detail, action, tone }) => (
            <Link className="tool-card" href={path} key={path}>
              <span className={"tool-icon " + tone}><Icon size={21} aria-hidden="true" /></span>
              <h3>{title}</h3>
              <p>{detail}</p>
              <span className="tool-action">{action}<ArrowRight size={16} aria-hidden="true" /></span>
            </Link>
          ))}
        </div>
      </section>
    </div>
  )
}
