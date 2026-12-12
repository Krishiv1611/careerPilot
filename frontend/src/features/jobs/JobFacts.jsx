import { Badge } from '../../components/ui/index.js';

function salaryLabel(salary) {
  if (!/^[A-Z]{3}$/.test(salary?.currency ?? '') || !Number.isFinite(salary.min) || !Number.isFinite(salary.max)) return '';
  const { min, max, currency, period } = salary;
  const range = (first, last) => first === last ? first : `${first}–${last}`;
  if (currency === 'INR' && period === 'year' && min >= 100000) {
    const format = (value) => new Intl.NumberFormat('en-IN', { maximumFractionDigits: 2 }).format(value / 100000);
    return `₹${range(format(min), format(max))} LPA`;
  }
  const format = new Intl.NumberFormat(currency === 'INR' ? 'en-IN' : 'en-US', {
    style: 'currency', currency, maximumFractionDigits: 2, minimumFractionDigits: 0,
  });
  return `${range(format.format(min), format.format(max))}${period ? `/${period}` : ''}`;
}

export function JobFacts({ job }) {
  const salary = salaryLabel(job.facts?.salary);
  const reasons = job.eligibility?.reasons ?? [];
  if (!salary && reasons.length === 0 && !job.closed_at) return null;
  return (
    <span className="flex flex-wrap items-center gap-1.5">
      {salary && <Badge>{salary}</Badge>}
      {job.closed_at && <Badge tone="warning">Closed</Badge>}
      {reasons.map((reason) => <Badge key={reason} tone={job.eligibility.status === 'ineligible' ? 'danger' : 'neutral'}>{reason}</Badge>)}
    </span>
  );
}
