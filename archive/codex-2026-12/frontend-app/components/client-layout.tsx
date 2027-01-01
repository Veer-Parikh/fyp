import type { ReactNode } from "react"
import { Navbar } from "@/components/navbar"

export function ClientLayout({ children }: { children: ReactNode }) {
  return (
    <div className="app-shell">
      <a className="skip-link" href="#main-content">Skip to content</a>
      <Navbar />
      <main className="main-shell" id="main-content">{children}</main>
    </div>
  )
}
