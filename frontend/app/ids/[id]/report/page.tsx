'use client';
import { ReportView } from '@/components/parts';
import { useRecording } from '@/components/ids/frame';

export default function ReportPage() {
  const { recording } = useRecording();
  return <ReportView file={`/api/recordings/${recording.id}/report.pdf`} version={recording.created} text="What happened, what to do about it and how far to trust it, for someone who wasn’t here." />;
}
