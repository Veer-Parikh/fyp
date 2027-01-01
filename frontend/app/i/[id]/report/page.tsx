'use client';
import { useInvestigation } from '@/components/investigation';

export default function ReportPage() {
  const { item, host } = useInvestigation();
  const file = `/api/investigations/${item.id}/report.pdf${host ? `?host=${encodeURIComponent(host)}` : ''}`;
  return (
    <div className="report">
      <div className="page-title"><h1>Report</h1><p>What happened, what to fix and how far to trust it, for someone who wasn’t here.</p></div>
      <div className="row"><a className="button solid" href={file} download>Download PDF</a><a className="button quiet" href={file} target="_blank">Open in a new tab</a></div>
      <iframe src={`${file}#view=FitH&toolbar=0`} title="Report preview" key={item.updated} />
    </div>
  );
}
