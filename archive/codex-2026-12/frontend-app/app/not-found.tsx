import Link from "next/link"

export default function NotFound() {
  return (
    <div className="page-frame">
      <header className="page-heading">
        <h1>Page unavailable</h1>
        <p>Choose a tool from the workspace overview.</p>
      </header>
      <Link className="button primary-button" href="/">Open overview</Link>
    </div>
  )
}
