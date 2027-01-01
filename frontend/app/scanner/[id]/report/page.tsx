'use client';
import { ReportView } from '@/components/parts';
import { useSystem } from '@/components/scanner/frame';

export default function ReportPage() {
  const { system } = useSystem();
  return <ReportView file={`/api/systems/${system.id}/report.pdf`} version={system.updated} text="What is exposed, what to fix and how far to trust it, for someone who wasn’t here." />;
}
