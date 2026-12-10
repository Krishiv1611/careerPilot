function RequirementList({ title, rows }) {
  if (!rows.length) return null;

  return (
    <section>
      <h4 className="text-sm font-semibold">{title}</h4>
      <ul className="mt-2 divide-y divide-border rounded-lg border border-border">
        {rows.map(({ requirement, status, evidence }) => (
          <li key={requirement} className="px-3 py-2.5 text-sm">
            <div className="flex justify-between gap-3">
              <span className="font-medium">{requirement}</span>
              <span className="text-xs text-muted-foreground">{status === 'met' ? 'Found' : 'Missing'}</span>
            </div>
            {evidence.map((line) => (
              <blockquote key={line} className="mt-1 break-words text-xs text-muted-foreground">{line}</blockquote>
            ))}
          </li>
        ))}
      </ul>
    </section>
  );
}

export default function FitReport({ report }) {
  const { must_have_met: met, must_have_total: total } = report.coverage;

  return (
    <div className="space-y-5 text-foreground">
      <div>
        <h3 className="font-semibold">Fit Report</h3>
        <p className="mt-1 text-sm text-muted-foreground">
          {total > 0 ? `${met} of ${total} detected must-haves found in the resume.` : 'No must-have skills were detected in the job description.'}
        </p>
        {report.eligibility ? (
          <ul className="mt-2 space-y-1 text-sm text-muted-foreground">
            {report.eligibility.reasons.map((reason) => <li key={reason}>{reason}</li>)}
          </ul>
        ) : null}
      </div>
      <RequirementList title="Must-have skills" rows={report.must_haves} />
      <RequirementList title="Other detected skills" rows={report.preferred} />
      <section>
        <div className="flex items-center justify-between gap-3">
          <h4 className="text-sm font-semibold">Resume checks</h4>
          <span className="rounded-full border border-border px-2 py-1 text-xs font-medium">
            {report.resume_check_score}% passed
          </span>
        </div>
        <ul className="mt-2 divide-y divide-border rounded-lg border border-border">
          {report.resume_checks.map(({ id, label, passed, detail }) => (
            <li key={id} className="px-3 py-2.5 text-sm">
              <div className="flex justify-between gap-3">
                <span>{label}</span>
                <span className="text-xs text-muted-foreground">{passed ? 'Pass' : 'Needs review'}</span>
              </div>
              {!passed ? <p className="mt-1 text-xs text-muted-foreground">{detail}</p> : null}
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}
