import { ArrowDownToLine } from 'lucide-react';
import { apiErrorMessage } from '../../app/api-errors.js';
import { Button, DropdownMenu, Tooltip, toast } from '../../components/ui/index.js';
import { downloadBlob } from '../../lib/download.js';
import { downloadResumeVersion } from '../../services/api.js';

export function DownloadMenu({ version, fileType }) {
  async function download() {
    try {
      const blob = await downloadResumeVersion(version.id);
      const extension = blob.type.includes('wordprocessingml.document') ? 'docx' : 'pdf';
      downloadBlob(blob, `careerpilot-resume.${extension}`);
    } catch (error) {
      toast.error(apiErrorMessage(error, 'Could not download this resume.'));
    }
  }

  if (version?.approval_status !== 'approved') {
    return (
      <Tooltip content="Approve the version before downloading.">
        <span tabIndex={0}><Button disabled leadingIcon={ArrowDownToLine} variant="secondary">Download</Button></span>
      </Tooltip>
    );
  }
  return (
    <DropdownMenu
      trigger={<Button leadingIcon={ArrowDownToLine} variant="secondary">Download</Button>}
      items={[{ label: fileType === 'docx' ? 'Download DOCX' : 'Download PDF', onSelect: download }]}
    />
  );
}
