import { useState } from 'react';
import { LayoutGroup, m, useReducedMotion } from 'framer-motion';
import { Link } from 'react-router-dom';
import { apiErrorMessage } from '../../app/api-errors.js';
import { Button, InlineNotice, ProvenanceBadge, Section } from '../../components/ui/index.js';
import { NumberTicker, ProgressRing, Stagger } from '../../motion/index.js';
import { spring } from '../../motion/tokens.js';
import { computeFitReport, getFitReport } from '../../services/api.js';

const FitFrame = m.div;
const percentLabel = (value) => `${value}%`;

function Requirements({ title, rows }) {
  if (!rows.length) return null;
  return (
    <div className="min-w-0">
      <h3 className="mb-2 text-title-3">{title}</h3>
      <Stagger className="divide-y divide-line">
        {rows.map(({ requirement, evidence, preferred }) => (
          <Stagger.Item key={requirement} className="py-3 text-callout">
            <p className="font-medium">{requirement}{preferred ? ' (preferred)' : ''}</p>
            {evidence?.map((excerpt, index) => <blockquote key={index} className="mt-1 border-l border-line pl-3 text-footnote text-fg-secondary">{excerpt}</blockquote>)}
          </Stagger.Item>
        ))}
      </Stagger>
    </div>
  );
}

export function FitPanel({ job }) {
  const reduced = useReducedMotion();
  const [report, setReport] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const required = report?.must_haves ?? [];
  const preferred = (report?.preferred ?? []).map((row) => ({ ...row, preferred: true }));
  const total = report?.coverage?.must_have_total ?? required.length;
  const met = report?.coverage?.must_have_met ?? required.filter(({ status }) => status === 'met').length;
  const percent = total ? Math.round(100 * met / total) : null;

  async function check() {
    setLoading(true);
    setError('');
    try {
      const reference = { job_id: job.id };
      const result = await getFitReport(reference).catch((cause) => {
        if (cause?.response?.status !== 404) throw cause;
        return computeFitReport(reference);
      });
      setReport(result);
    } catch (cause) {
      setError(apiErrorMessage(cause, 'Could not check fit for this posting.'));
    } finally {
      setLoading(false);
    }
  }

  return (
    <Section title="Match" description="Compare the posting with evidence from your latest resume.">
      <LayoutGroup id={`job-${job.id}`}>
        <FitFrame
          className={report ? 'grid gap-4 rounded-lg border border-line bg-surface p-4' : 'justify-self-start'}
          layoutId={reduced ? undefined : `fit-${job.id}`}
          transition={spring.smooth}
        >
          {report ? (
            <>
              <div className="flex flex-wrap items-center gap-4">
                {percent !== null && <ProgressRing value={percent} label="Must-haves met" tone="accent" />}
                <div className="grid gap-1">
                  {percent !== null ? (
                    <>
                      <p className="text-title-2"><NumberTicker value={percent} format={percentLabel} trigger="mount" /></p>
                      <p className="text-footnote text-fg-secondary">{met} of {total} detected requirements met</p>
                    </>
                  ) : <p className="text-callout text-fg-secondary">No mandatory requirements were detected.</p>}
                  <ProvenanceBadge provenance={report.provenance} />
                </div>
              </div>
              <div className="grid gap-4 sm:grid-cols-2">
                <Requirements title="Evidence found" rows={[...required, ...preferred].filter(({ status }) => status === 'met')} />
                <Requirements title="Gaps" rows={[...required, ...preferred].filter(({ status }) => status === 'missing')} />
              </div>
            </>
          ) : <Button variant="secondary" loading={loading} onClick={check}>Check fit</Button>}
        </FitFrame>
      </LayoutGroup>
      {error && (
        <InlineNotice tone="danger" action={<Button variant="link" size="sm" asChild><Link to="/profile">Open your profile</Link></Button>}>{error}</InlineNotice>
      )}
    </Section>
  );
}
