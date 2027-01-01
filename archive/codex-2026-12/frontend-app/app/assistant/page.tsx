import { KnowledgeWorkspace } from "@/components/knowledge-workspace"

export default function AssistantPage() {
  return (
    <div className="page-frame">
      <div className="page-context">Workspace <span aria-hidden="true">/</span> Assistant</div>
      <header className="page-heading">
        <h1>Knowledge assistant</h1>
        <p>Ask a security question and inspect the references used in the answer.</p>
      </header>
      <KnowledgeWorkspace />
    </div>
  )
}
