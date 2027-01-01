"use client"

import Link from "next/link"
import { usePathname } from "next/navigation"
import { Activity, BookOpen, LayoutGrid, Radio, Shield, SquareCheck } from "lucide-react"

const links = [
  { href: "/", label: "Overview", icon: LayoutGrid },
  { href: "/ids", label: "Intrusion detection", mobile: "IDS", icon: Activity },
  { href: "/live", label: "Live traffic", mobile: "Live", icon: Radio },
  { href: "/security", label: "Findings", icon: SquareCheck },
  { href: "/assistant", label: "Assistant", icon: BookOpen },
]

export function Navbar() {
  const pathname = usePathname()
  return (
    <aside className="app-sidebar">
      <Link className="brand" href="/" aria-label="IDS XAI Suite home">
        <span className="brand-mark"><Shield size={20} aria-hidden="true" /></span>
        <span><strong>IDS XAI</strong><small>Security workspace</small></span>
      </Link>
      <nav className="app-nav" aria-label="Main navigation">
        {links.map(({ href, label, mobile, icon: Icon }) => (
          <Link href={href} key={href} aria-current={pathname === href ? "page" : undefined} aria-label={label}>
            <Icon size={18} strokeWidth={1.8} aria-hidden="true" />
            <span className={mobile ? "desktop-label" : undefined}>{label}</span>
            {mobile && <span className="mobile-label" aria-hidden="true">{mobile}</span>}
          </Link>
        ))}
      </nav>
    </aside>
  )
}
