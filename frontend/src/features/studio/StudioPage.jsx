import { useCallback, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { apiErrorMessage } from '../../app/api-errors.js';
import { Button, InlineNotice, PageHeader, Skeleton } from '../../components/ui/index.js';
import { useResource } from '../../lib/useResource.js';
import {
  analyzeResumeForJob, computeFitReport, getAllJobs, getAllResumes, getFitReport, getResumeVersions,
  promptResumeVersion, reviewResumeVersion, saveResumeDraft, tailorResume,
} from '../../services/api.js';
import { DocumentPane } from './DocumentPane.jsx';
import { DownloadMenu } from './DownloadMenu.jsx';
import { Inspector } from './Inspector.jsx';
import { buildReviewPayload, reviewProgress } from './resume-proposals.js';
import { TargetBar } from './TargetBar.jsx';
import { VersionMenu } from './VersionMenu.jsx';

export function StudioPage() {
  const [query] = useSearchParams();
  const resumes = useResource(getAllResumes);
  const jobs = useResource(getAllJobs);
  const [chosenResume, setResume] = useState('');
  const [chosenJob, setJob] = useState(query.get('job'));
  const [pastedDescription, setDescription] = useState('');
  const [selectedVersion, setSelectedVersion] = useState('');
  const [newVersions, setNewVersions] = useState([]);
  const [decisions, setDecisions] = useState({});
  const [tab, setTab] = useState('checks');
  const [busy, setBusy] = useState('');
  const [error, setError] = useState('');
  const [aiUnavailable, setAiUnavailable] = useState(false);

  const availableResumes = resumes.data ?? [];
  const resume = availableResumes.find(({ id }) => id === chosenResume) ?? availableResumes[0];
  const resumeId = resume?.id ?? '';
  const loadVersions = useCallback(() => getResumeVersions(resumeId), [resumeId]);
  const versionResults = useResource(resumeId ? loadVersions : null);

  const recent = newVersions.filter(({ resume_id: source }) => source === resumeId);
  const versions = [...recent, ...(versionResults.data ?? []).filter(({ id }) => !recent.some((item) => item.id === id))];
  const version = versions.find(({ id }) => id === selectedVersion)
    ?? (chosenJob ? versions.find(({ job_id: target }) => target === chosenJob) : chosenJob === null ? versions[0] : null)
    ?? null;
  const targetJob = version ? version.job_id : chosenJob;
  const jobId = jobs.data?.some(({ id }) => id === targetJob) ? targetJob : '';
  const description = jobId ? '' : version?.job_description ?? pastedDescription;
  const reportId = version?.id;
  const reportJob = version?.job_id;
  const loadReport = useCallback(async () => {
    const reference = { resume_version_id: reportId, ...(reportJob ? { job_id: reportJob } : {}) };
    try {
      return await getFitReport(reference);
    } catch (cause) {
      if (reportJob && cause?.response?.status === 404) return computeFitReport(reference);
      throw cause;
    }
  }, [reportId, reportJob]);
  const report = useResource(reportId && !version.fit_report ? loadReport : null);

  function selectVersion(next) {
    setSelectedVersion(next.id);
    setDecisions({});
  }

  function storeDraft(next, destination = 'changes') {
    setNewVersions((current) => [next, ...current.filter(({ id }) => id !== next.id)]);
    selectVersion(next);
    setTab(destination);
  }

  function resetSelection() {
    setSelectedVersion('');
    setDecisions({});
    setError('');
  }

  async function run(kind, operation, destination) {
    if (busy) return false;
    setBusy(kind);
    setError('');
    try {
      storeDraft(await operation(), destination);
      return true;
    } catch (cause) {
      if (cause?.response?.data?.detail?.code === 'ai_unavailable') setAiUnavailable(true);
      else setError(apiErrorMessage(cause, 'Could not update this resume version.'));
      return false;
    } finally {
      setBusy('');
    }
  }

  const analyze = () => run('analysis', () => analyzeResumeForJob({
    resume_id: resumeId,
    ...(jobId ? { job_id: jobId } : { job_description: description }),
  }), 'checks');
  const edit = (instruction) => run('edit', () => promptResumeVersion(version.id, instruction));

  function approve() {
    const changes = version.changes ?? [];
    if (reviewProgress(changes, decisions).complete) run('approval', () => reviewResumeVersion(version.id, buildReviewPayload(changes, decisions)));
  }

  return (
    <div className="grid min-w-0 gap-6">
      <PageHeader
        title="Resume Studio"
        actions={<><VersionMenu versions={versions} active={version} onSelect={selectVersion} /><DownloadMenu version={version} fileType={resume?.file_type} /></>}
      />
      {(resumes.error || jobs.error || versionResults.error) && (
        <InlineNotice tone="danger" action={<Button size="sm" variant="secondary" onClick={() => { resumes.reload(); jobs.reload(); versionResults.reload(); }}>Retry</Button>}>
          Could not load all workspace information.
        </InlineNotice>
      )}
      {resumes.loading && <div role="status" aria-label="Loading resumes"><Skeleton /></div>}
      {resumes.data?.length === 0 && <InlineNotice action={<Button size="sm" variant="link" asChild><Link to="/profile">Upload a resume</Link></Button>}>Add a resume before analyzing a role.</InlineNotice>}
      {aiUnavailable && <InlineNotice tone="warning">AI drafting is unavailable right now.</InlineNotice>}
      {error && <InlineNotice tone="danger">{error}</InlineNotice>}
      <TargetBar
        resumes={availableResumes} jobs={jobs.data ?? []} resumeId={resumeId} jobId={jobId} description={description}
        onResume={(id) => { setResume(id); resetSelection(); }}
        onJob={(id) => { setJob(id); setDescription(''); resetSelection(); }}
        onDescription={(value) => { setDescription(value); setJob(''); resetSelection(); }}
        onAnalyze={analyze} onTailor={() => run('tailor', () => tailorResume({ resume_id: resumeId, job_id: jobId }))}
        busy={busy} aiUnavailable={aiUnavailable}
      />
      <div className="grid min-w-0 items-start gap-6 lg:grid-cols-12">
        <div className="min-w-0 lg:col-span-7">
          <DocumentPane
            key={version?.id ?? resumeId}
            resume={resume} version={version} busy={busy} onEdit={edit}
            onDraft={(content) => run('draft', () => saveResumeDraft(version.id, content))}
          />
        </div>
        <div className="min-w-0 lg:col-span-5">
          <Inspector
            tab={tab} onTab={setTab} version={version} onUseDraft={storeDraft}
            report={version?.fit_report ? { data: version.fit_report } : report}
            decisions={decisions} busy={Boolean(busy)} onApprove={approve} onClarify={edit}
            onDecision={(id, decision) => setDecisions((current) => ({ ...current, [id]: decision }))}
          />
        </div>
      </div>
    </div>
  );
}
