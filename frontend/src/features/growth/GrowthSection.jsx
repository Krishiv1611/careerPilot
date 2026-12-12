import { useEffect, useRef, useState } from 'react';
import { ChartNoAxesColumnIncreasing, RefreshCw } from 'lucide-react';
import { Link, useLocation, useSearchParams } from 'react-router-dom';
import { apiErrorMessage } from '../../app/api-errors.js';
import { Button, EmptyState, InlineNotice, Section, Skeleton, Stat } from '../../components/ui/index.js';
import { useResource } from '../../lib/useResource.js';
import { getGrowthPlan, refreshGrowthPlan } from '../../services/api.js';
import { BlueprintSheet } from './BlueprintSheet.jsx';
import { PriorityList } from './PriorityList.jsx';

export function GrowthSection() {
  const { hash } = useLocation();
  const anchor = useRef(null);
  useEffect(() => {
    if (hash === '#growth') anchor.current?.scrollIntoView?.({ block: 'start' });
  }, [hash]);
  const resource = useResource(getGrowthPlan);
  const [local, setLocal] = useState(null);
  const [choice, setChoice] = useState(null);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState('');
  const [query, setQuery] = useSearchParams();
  const plan = local ?? resource.data;
  const priorities = plan?.priorities ?? [];
  const linkedSkill = query.get('skill')?.trim().toLowerCase();
  const linked = linkedSkill && priorities.find((item) => (item.skill_key ?? item.skill.toLowerCase()) === linkedSkill && item.blueprint_available);
  const active = choice ?? (linkedSkill && { skill: linkedSkill, priority: linked, expanded: true });

  async function refresh() {
    setRefreshing(true);
    setError('');
    try {
      setLocal(await refreshGrowthPlan());
    } catch (cause) {
      setError(apiErrorMessage(cause, 'Could not refresh your plan.'));
    } finally {
      setRefreshing(false);
    }
  }

  function close() {
    setChoice(null);
    if (linkedSkill) setQuery((previous) => { previous.delete('skill'); return previous; }, { replace: true });
  }

  return (
    <Section id="growth" ref={anchor} className="scroll-mt-20" title="Growth" description="Skills that keep appearing in roles you've targeted."
      actions={<Button variant="secondary" leadingIcon={RefreshCw} loading={refreshing} onClick={refresh}>Refresh plan</Button>}>
      {resource.loading && !plan && <div role="status" aria-label="Loading the growth plan"><Skeleton /></div>}
      {resource.error && !plan && <InlineNotice tone="danger" action={<Button size="sm" variant="secondary" onClick={resource.reload}>Retry</Button>}>Could not load the growth plan.</InlineNotice>}
      {error && <InlineNotice tone="danger">{error}</InlineNotice>}
      {plan && (
        <>
          <div className="grid grid-cols-3 gap-3 rounded-lg border border-line bg-surface p-4">
            <Stat label="Priorities done" value={priorities.filter(({ status }) => status === 'completed').length} />
            <Stat label="Evidence links" value={priorities.filter(({ evidence_url: url }) => url).length} />
            <Stat label="Roles analyzed" value={plan.evidence_source_count} />
          </div>
          <section aria-label="Priorities" className="grid gap-4">
            {priorities.length ? (
              <PriorityList priorities={priorities} total={plan.evidence_source_count} onOpen={(priority, expanded = true) => setChoice({ priority, expanded })} />
            ) : <EmptyState icon={ChartNoAxesColumnIncreasing} title="No priorities yet"
              description="Analyze roles in Resume Studio, then refresh your plan."
              action={<Button asChild variant="secondary"><Link to="/jobs">Find jobs</Link></Button>} />}
          </section>
        </>
      )}
      {active && (
        <BlueprintSheet key={active.skill ?? active.priority.id} {...active} onClose={close}
          onComplete={(result) => setLocal({ ...plan, priorities: priorities.map((priority) => priority.id === result.id ? result : priority) })} />
      )}
    </Section>
  );
}
