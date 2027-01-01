import { InvestigationFrame } from '@/components/investigation';
export default function Layout({ children }: { children: React.ReactNode }) {
  return <InvestigationFrame>{children}</InvestigationFrame>;
}
