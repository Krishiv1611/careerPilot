import { BriefcaseBusiness } from 'lucide-react';
import { Link } from 'react-router-dom';
import { Button, EmptyState, Section, Stat } from '../../components/ui/index.js';
import { primaryStages } from '../applications/pipeline.js';

const stages = primaryStages.slice(0, -1);

export function PipelineStats({ applications }) {
  const counts = applications.reduce((result, { status }) => ({ ...result, [status]: (result[status] ?? 0) + 1 }), {});
  return (
    <Section title="Pipeline">
      {applications.length ? (
        <div className="grid grid-cols-2 divide-line rounded-lg border border-line bg-surface min-[34rem]:grid-cols-5 min-[34rem]:divide-x">
          {stages.map((stage) => (
            <Link key={stage} to={`/applications?status=${encodeURIComponent(stage)}`} className="min-w-0 px-3 py-4 hover:bg-surface-sunken focus-visible:outline-offset-[-2px]">
              <Stat label={stage} value={counts[stage] ?? 0} />
            </Link>
          ))}
        </div>
      ) : <EmptyState icon={BriefcaseBusiness} title="No applications yet" action={<Button asChild size="sm"><Link to="/jobs">Find jobs</Link></Button>} />}
    </Section>
  );
}
