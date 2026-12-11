import { useState } from 'react';
import { ArrowDownToLine } from 'lucide-react';
import { apiErrorMessage } from '../../app/api-errors.js';
import { Button, InlineNotice, Section } from '../../components/ui/index.js';
import { downloadBlob } from '../../lib/download.js';
import { getWorkspaceArchive } from '../../services/api.js';

export function DataSection() {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  async function exportData() {
    setLoading(true);
    setError('');
    try {
      const { blob, disposition } = await getWorkspaceArchive();
      downloadBlob(blob, 'careerpilot-export.zip', disposition);
    } catch (cause) {
      setError(apiErrorMessage(cause, 'Could not export your workspace.'));
    } finally {
      setLoading(false);
    }
  }

  return (
    <Section title="Data" description="Download your saved workspace records and uploaded resume files.">
      <Button className="justify-self-start" variant="secondary" leadingIcon={ArrowDownToLine} loading={loading} onClick={exportData}>Export workspace</Button>
      {error && <InlineNotice tone="danger">{error}</InlineNotice>}
    </Section>
  );
}
