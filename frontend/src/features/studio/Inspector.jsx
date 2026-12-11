import { LayoutTabs } from '../../components/ui/LayoutTabs.jsx';
import { ChangesTab } from './ChangesTab.jsx';
import { ChecksTab } from './ChecksTab.jsx';
import { EvidenceTab } from './EvidenceTab.jsx';

const tabs = [{ value: 'checks', label: 'Checks' }, { value: 'evidence', label: 'Evidence' }, { value: 'changes', label: 'Changes' }];

export function Inspector({ tab, onTab, report, version, onUseDraft, ...reviewProps }) {
  return (
    <aside aria-label="Resume inspector" className="min-w-0 lg:sticky lg:top-16">
      <LayoutTabs aria-label="Resume review" items={tabs} value={tab} onValueChange={onTab} variant="segmented">
        <div className="pt-4">
          {tab === 'checks' && <ChecksTab report={report.data} loading={report.loading} error={report.error} onRetry={report.reload} />}
          {tab === 'changes' && <ChangesTab version={version} {...reviewProps} />}
          {tab === 'evidence' && <EvidenceTab key={version?.id ?? 'none'} version={version} onApprove={onUseDraft} />}
        </div>
      </LayoutTabs>
    </aside>
  );
}
