import { useEffect, useRef, useState, useMemo } from 'react';
import {
  Check,
  Download,
  Eye,
  FileClock,
  Github,
  Loader2,
  Send,
  Sparkles,
  TriangleAlert,
  X,
  Code,
  Split,
  FileText,
} from 'lucide-react';
import { motion, AnimatePresence, useReducedMotion } from 'framer-motion';
import { useSearchParams } from 'react-router-dom';

import {
  analyzeResumeForJob,
  approveGitHubEvidence,
  connectGitHub,
  disconnectGitHub,
  downloadResumeVersion,
  findGitHubEvidence,
  getAllJobs,
  getAllResumes,
  getGitHubRepositories,
  getGitHubStatus,
  getResumeVersions,
  promptResumeVersion,
  reviewResumeVersion,
  saveResumeDraft,
  enhanceBullet,
  exportPdfDirect,
  reviewResumeEvidence,
} from '../services/api';
import { buildReviewPayload, reviewProgress } from '../app/resume-proposals';
import { buildEvidenceApprovalPayload, initialEvidenceDraft } from '../app/github-evidence';
import {
  StudioCard,
  StudioBadge,
  StudioButton,
} from '../components/studio/StudioPrimitives';
import { cn } from '../lib/utils';

const MotionDiv = motion.div;
const computeDiffLines = (originalText, editedText) => {
  const origLines = (originalText || '').split('\n');
  const remLines = (editedText || '').split('\n');
  const maxLines = Math.max(origLines.length, remLines.length);
  const diff = [];

  for (let i = 0; i < maxLines; i++) {
    const orig = origLines[i] !== undefined ? origLines[i] : null;
    const rem = remLines[i] !== undefined ? remLines[i] : null;

    if (orig === rem) {
      diff.push({
        lineNumber: i + 1,
        type: 'unchanged',
        text: orig,
      });
    } else {
      if (orig !== null) {
        diff.push({
          lineNumber: i + 1,
          type: 'removed',
          text: orig,
        });
      }
      if (rem !== null) {
        diff.push({
          lineNumber: i + 1,
          type: 'added',
          text: rem,
        });
      }
    }
  }
  return diff;
};

const EvidenceReview = ({ data, loading, error, retry }) => (
  <StudioCard variant="default" className="space-y-5 p-5">
    <div>
      <h2 className="text-base font-semibold text-foreground">Evidence review</h2>
      <p className="mt-1 text-sm text-muted-foreground">Review wording and measurements found in this draft.</p>
    </div>
    {error ? (
      <div role="alert" className="flex flex-wrap items-center justify-between gap-3 text-sm text-rose-700">
        <p>{error}</p>
        <StudioButton variant="secondary" size="sm" onClick={retry}>Retry review</StudioButton>
      </div>
    ) : loading ? (
      <p role="status" className="text-sm text-muted-foreground">Reviewing this draft...</p>
    ) : !data ? (
      <p className="text-sm text-muted-foreground">Add resume text to review it.</p>
    ) : (
      <>
        <section className="border-t border-border pt-4">
          <h3 className="text-sm font-semibold text-foreground">Wording to strengthen</h3>
          {data.wording_findings.length ? (
            <ul className="mt-2 max-h-80 divide-y divide-[#1F2937] overflow-auto">
              {data.wording_findings.map((finding, index) => (
                <li key={index} className="py-3 text-sm">
                  <p className="font-medium text-amber-700">{finding.term} <span className="ml-2 font-normal text-muted-foreground">Line {finding.line_number}</span></p>
                  <blockquote className="mt-2 break-words border-l-2 border-border pl-3 text-foreground">{finding.excerpt}</blockquote>
                  <p className="mt-2 text-muted-foreground">{finding.suggestion}</p>
                </li>
              ))}
            </ul>
          ) : (
            <p className="mt-2 text-sm text-muted-foreground">The wording check found no generic phrases from its list.</p>
          )}
        </section>
        <section className="border-t border-border pt-4">
          <h3 className="text-sm font-semibold text-foreground">Measurements in your bullets</h3>
          <p className="mt-2 text-sm text-muted-foreground">
            {data.measured_bullets.length} of {data.bullets_count} detected bullets contain a measurement. Check each against your project records.
          </p>
          {data.measured_bullets.length > 0 && (
            <ul className="mt-2 max-h-64 divide-y divide-[#1F2937] overflow-auto">
              {data.measured_bullets.map((bullet) => (
                <li key={bullet.line_number} className="py-3 text-sm">
                  <p className="font-medium text-emerald-700">{bullet.measures.join(', ')} <span className="ml-2 font-normal text-muted-foreground">Line {bullet.line_number}</span></p>
                  <blockquote className="mt-2 break-words border-l-2 border-border pl-3 text-foreground">{bullet.excerpt}</blockquote>
                </li>
              ))}
            </ul>
          )}
        </section>
      </>
    )}
  </StudioCard>
);

const StudioCodeEditor = ({
  value,
  onChange,
  onEnhanceBullet,
  isEnhancing,
  enhanceFeedback,
  onPrompt,
  instruction,
  setInstruction,
  working,
  hasDraftEdits,
  onOpenDiffPreview,
  onDirectPdfDownload,
  isDownloadingPdf,
  isScoringLive,
}) => {
  const textareaRef = useRef(null);
  const gutterRef = useRef(null);

  const lines = useMemo(() => (value || '').split('\n'), [value]);
  const lineCount = Math.max(1, lines.length);

  const stats = useMemo(() => {
    const raw = value || '';
    const words = raw.trim().split(/\s+/).filter(Boolean).length;
    const chars = raw.length;
    return { words, chars };
  }, [value]);

  const handleScroll = (e) => {
    if (gutterRef.current) {
      gutterRef.current.scrollTop = e.target.scrollTop;
    }
  };

  const triggerEnhance = () => {
    onEnhanceBullet(textareaRef.current);
  };

  return (
    <div className="flex flex-col rounded-2xl border border-border bg-canvas overflow-hidden">
      {/* Editor Toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border bg-card px-4 py-2.5 text-xs text-foreground">
        <div className="flex items-center gap-2">
          <span className="flex items-center gap-1.5 font-bold text-foreground">
            <FileText className="h-3.5 w-3.5 text-primary" />
            Resume draft
          </span>
          <span className="rounded bg-muted border border-border px-2 py-0.5 text-[10px] font-mono text-muted-foreground">
            {lineCount} lines · {stats.words} words
          </span>
          {isScoringLive ? (
            <span className="inline-flex items-center gap-1 text-[11px] text-emerald-700">
              <span className="h-1.5 w-1.5 rounded-full bg-emerald-400 animate-pulse" />
              Scoring...
            </span>
          ) : (
            <span className="text-xs text-muted-foreground">{hasDraftEdits ? 'Unsaved edits' : 'Saved version'}</span>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={triggerEnhance}
            disabled={isEnhancing || working}
            title="Place the cursor on a bullet or select part of one"
            className="inline-flex items-center gap-1.5 rounded-lg border border-amber-200 bg-amber-50 px-2.5 py-1 text-xs font-bold text-amber-700 hover:bg-amber-50 disabled:opacity-50 transition cursor-pointer"
          >
            {isEnhancing ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Sparkles className="h-3.5 w-3.5 text-amber-700" />}
            Polish bullet
          </button>

          {onOpenDiffPreview && (
            <button
              type="button"
              onClick={onOpenDiffPreview}
              className="inline-flex items-center gap-1 rounded-lg border border-border bg-muted hover:bg-accent px-2 py-1 text-xs font-bold text-foreground transition cursor-pointer"
            >
              <Code className="h-3.5 w-3.5 text-primary" />
              Diff
            </button>
          )}

          <button
            type="button"
            onClick={onDirectPdfDownload}
            disabled={isDownloadingPdf}
            className="inline-flex items-center gap-1 rounded-lg bg-primary hover:hover:px-2.5 py-1 text-xs font-bold text-primary-foreground transition cursor-pointer disabled:opacity-50"
          >
            {isDownloadingPdf ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Download className="h-3.5 w-3.5" />}
            PDF
          </button>
        </div>
      </div>

      {enhanceFeedback && (
        <div className="border-b border-amber-200 bg-amber-50 px-4 py-2 text-xs font-medium text-amber-700">
          {enhanceFeedback}
        </div>
      )}

      {/* Editor Body with Synchronized Line Numbers */}
      <div className="flex flex-1 min-h-[500px] max-h-[680px]">
        {/* Line Numbers Gutter */}
        <div
          ref={gutterRef}
          className="w-12 select-none overflow-hidden bg-muted py-4 pr-3 text-right font-mono text-xs text-muted-foreground border-r border-border"
          aria-hidden="true"
        >
          {Array.from({ length: lineCount }, (_, i) => (
            <div key={i + 1} className="h-6 leading-6">
              {i + 1}
            </div>
          ))}
        </div>

        {/* Textarea */}
        <textarea
          ref={textareaRef}
          value={value}
          onChange={(e) => onChange(e.target.value)}
          readOnly={working}
          aria-label="Resume text"
          onScroll={handleScroll}
          rows={22}
          placeholder="Paste or edit resume text here..."
          className="flex-1 resize-none bg-canvas py-4 px-4 font-mono text-sm leading-6 text-foreground outline-none text-muted-foreground focus:ring-0"
          spellCheck="false"
        />
      </div>

      {/* Prompt Bar */}
      <div className="border-t border-border bg-card p-3 flex gap-2">
        <input
          value={instruction}
          onChange={(event) => setInstruction(event.target.value)}
          onKeyDown={(event) => event.key === 'Enter' && onPrompt()}
          placeholder="Example: Put the Python project first"
          className="h-9 min-w-0 flex-1 rounded-xl border border-border bg-muted px-3 text-xs text-foreground text-muted-foreground outline-none focus:border-primary focus:ring-1 focus:ring-cyan-500"
        />
        <button
          type="button"
          onClick={onPrompt}
          disabled={!instruction.trim() || working || hasDraftEdits}
          className="grid h-9 w-9 shrink-0 place-items-center rounded-xl bg-primary text-primary-foreground hover:brightness-105 disabled:opacity-40 disabled:cursor-not-allowed cursor-pointer"
          aria-label="Apply prompt"
        >
          {working ? <Loader2 className="h-4 w-4 animate-spin" /> : <Send className="h-4 w-4" />}
        </button>
      </div>
    </div>
  );
};

const LiveDiffPreviewDeck = ({
  originalText,
  editedText,
  onClose,
}) => {
  const diffLines = useMemo(
    () => computeDiffLines(originalText, editedText),
    [originalText, editedText]
  );

  const changesCount = useMemo(() => {
    return diffLines.filter((l) => l.type === 'added' || l.type === 'removed').length;
  }, [diffLines]);

  return (
    <StudioCard variant="default" className="p-5 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-border pb-3">
        <div>
          <div className="flex items-center gap-2">
            <span className="inline-flex items-center gap-1 rounded-md bg-emerald-50 border border-emerald-200 px-2 py-0.5 text-xs font-bold text-emerald-700">
              <Code className="h-3.5 w-3.5" />
              Draft changes
            </span>
            <span className="text-xs font-semibold text-muted-foreground">
              {changesCount} changed lines
            </span>
          </div>
          <p className="mt-1 text-xs text-muted-foreground">
            Compare the saved version with your current editor text.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={onClose}
            className="rounded-xl border border-border bg-muted hover:bg-accent px-3 py-1.5 text-xs font-bold text-foreground cursor-pointer"
          >
            Back to editor
          </button>
        </div>
      </div>

      {/* Diff Table with Line Numbers */}
      <div className="overflow-x-auto max-h-[500px] rounded-xl border border-border bg-canvas">
        <div className="min-w-full divide-y divide-[#1F2937]/50 font-mono text-xs">
          {diffLines.map((line, idx) => (
            <div
              key={idx}
              className={cn(
                'flex items-stretch leading-6',
                line.type === 'added' && 'bg-emerald-50 text-emerald-700 border-l-2 border-emerald-400',
                line.type === 'removed' && 'bg-rose-50 text-rose-700 border-l-2 border-rose-400 line-through',
                line.type === 'unchanged' && 'text-foreground hover:bg-card'
              )}
            >
              <div className="w-12 shrink-0 py-1 pr-3 text-right text-muted-foreground select-none border-r border-border bg-muted">
                {line.lineNumber}
              </div>
              <div className="w-6 shrink-0 py-1 text-center font-bold select-none text-muted-foreground">
                {line.type === 'added' ? '+' : line.type === 'removed' ? '-' : ' '}
              </div>
              <div className="flex-1 min-w-0 py-1 px-3 whitespace-pre-wrap break-words">
                {line.text || ' '}
              </div>
            </div>
          ))}
        </div>
      </div>
    </StudioCard>
  );
};

const RequirementsPanel = ({ review, isScoringLive }) => {
  const ats = review?.ats_diagnostic;
  const alignment = review?.job_alignment;

  if (!ats) {
    return (
      <StudioCard variant="default" className="p-5">
        <h2 className="text-base font-semibold text-foreground">Resume checks</h2>
        <p className="mt-2 text-sm text-muted-foreground">{isScoringLive ? 'Checking your draft...' : 'Complete an evidence review to see your resume checks.'}</p>
      </StudioCard>
    );
  }

  const gradeColors = {
    A: 'bg-emerald-50 text-emerald-700 border-emerald-200',
    B: 'bg-accent text-primary border-blue-200',
    C: 'bg-amber-50 text-amber-700 border-amber-200',
    'Needs Work': 'bg-rose-50 text-rose-700 border-rose-200',
  };

  return (
    <StudioCard variant="default" className="p-5">
      <div className="flex items-center justify-between border-b border-border pb-4">
        <div>
          <div className="flex items-center gap-2">
            <h2 className="text-sm font-bold text-foreground">Resume checks</h2>
            {isScoringLive && (
              <span className="inline-block h-2 w-2 rounded-full bg-emerald-400 " title="Live scoring..." />
            )}
          </div>
          <p className="text-[11px] text-muted-foreground">CareerPilot rubric for resume text and job keywords</p>
        </div>
        <div className="flex items-center gap-2">
          <span className="text-xl font-bold text-foreground">
            {ats.overall_score}
            <span className="text-xs text-muted-foreground font-normal">/100</span>
          </span>
          <span className={cn('rounded-md border px-2 py-0.5 text-xs font-bold', gradeColors[ats.grade] || 'bg-muted text-foreground border-border')}>
            {ats.grade}
          </span>
        </div>
      </div>

      <div className="mt-4 space-y-3">
        <div>
          <div className="flex justify-between text-xs font-medium text-foreground">
            <span>Text structure & contact</span>
            <span className="font-bold text-emerald-700">{ats.breakdown?.parseability ?? 0}/25</span>
          </div>
          <div className="mt-1 h-1.5 w-full rounded-full bg-accent">
            <div
              className="h-1.5 rounded-full bg-emerald-400 "
              style={{ width: `${Math.min(100, ((ats.breakdown?.parseability ?? 0) / 25) * 100)}%` }}
            />
          </div>
        </div>

        <div>
          <div className="flex justify-between text-xs font-medium text-foreground">
            <span>Keyword Match</span>
            <span className="font-bold text-primary">{ats.breakdown?.keyword_match ?? 0}/35</span>
          </div>
          <div className="mt-1 h-1.5 w-full rounded-full bg-accent">
            <div
              className="h-1.5 rounded-full bg-primary "
              style={{ width: `${Math.min(100, ((ats.breakdown?.keyword_match ?? 0) / 35) * 100)}%` }}
            />
          </div>
        </div>

        <div>
          <div className="flex justify-between text-xs font-medium text-foreground">
            <span>Action verbs & measurements</span>
            <span className="font-bold text-blue-700">{ats.breakdown?.action_metrics ?? 0}/25</span>
          </div>
          <div className="mt-1 h-1.5 w-full rounded-full bg-accent">
            <div
              className="h-1.5 rounded-full bg-blue-400 "
              style={{ width: `${Math.min(100, ((ats.breakdown?.action_metrics ?? 0) / 25) * 100)}%` }}
            />
          </div>
        </div>

        <div>
          <div className="flex justify-between text-xs font-medium text-foreground">
            <span>Structural Completeness</span>
            <span className="font-bold text-teal-700">{ats.breakdown?.structure_hygiene ?? 0}/15</span>
          </div>
          <div className="mt-1 h-1.5 w-full rounded-full bg-accent">
            <div
              className="h-1.5 rounded-full bg-teal-400 "
              style={{ width: `${Math.min(100, ((ats.breakdown?.structure_hygiene ?? 0) / 15) * 100)}%` }}
            />
          </div>
        </div>
      </div>

      {ats.feedback && ats.feedback.length > 0 && (
        <div className="mt-4 rounded-xl border border-amber-200 bg-amber-500/[0.06] p-3">
          <p className="text-[11px] font-bold uppercase tracking-wider text-amber-700">Suggested checks</p>
          <ul className="mt-2 space-y-1.5 text-xs text-foreground">
            {ats.feedback.map((item, idx) => (
              <li key={idx} className="flex items-start gap-1.5">
                <span className="text-amber-700 mt-0.5">•</span>
                <span>{item}</span>
              </li>
            ))}
          </ul>
        </div>
      )}

      <div className="mt-5 border-t border-border pt-4">
        <h3 className="text-sm font-semibold text-foreground">Job keywords</h3>
        {alignment.has_target ? (
          <div className="mt-3 space-y-4">
            {alignment.matched_skills.length > 0 && (
              <ul className="space-y-2">
                {alignment.matched_skills.map(({ skill, excerpts }) => (
                  <li key={skill} className="rounded-lg border border-border p-3 text-sm">
                    <p className="font-semibold text-emerald-700">{skill}</p>
                    {excerpts.length > 0 && <blockquote className="mt-1 break-words text-muted-foreground">{excerpts[0]}</blockquote>}
                  </li>
                ))}
              </ul>
            )}
            {alignment.required_gaps.length > 0 && (
              <p className="text-sm text-amber-700">Required keywords to review: {alignment.required_gaps.join(', ')}</p>
            )}
            {alignment.other_gaps.length > 0 && (
              <p className="text-sm text-muted-foreground">Other job keywords to review: {alignment.other_gaps.join(', ')}</p>
            )}
            {!alignment.matched_skills.length && !alignment.required_gaps.length && !alignment.other_gaps.length && (
              <p className="text-sm text-muted-foreground">Review the job description directly. Its text yielded no recognized skill keywords.</p>
            )}
          </div>
        ) : (
          <p className="mt-2 text-sm text-muted-foreground">Select a job or paste its description to compare keywords.</p>
        )}
      </div>
    </StudioCard>
  );
};

const SuggestionsPanel = ({
  version,
  githubStatus,
  repositories,
  selectedRepositories,
  githubProjects,
  githubWorking,
  onConnect,
  onToggleRepository,
  onSearchEvidence,
  onApproveProject,
  onDisconnect,
}) => (
  <StudioCard variant="default" className="p-5">
    <h2 className="text-sm font-bold text-foreground">Evidence suggestions</h2>
    <div className="mt-4 rounded-xl border border-border bg-muted p-4">
      <div className="flex items-center gap-2">
        <Github className="h-4 w-4 text-muted-foreground" />
        <p className="text-xs font-bold text-foreground">GitHub evidence</p>
      </div>

      {!githubStatus.configured ? (
        <p className="mt-2 text-xs leading-relaxed text-muted-foreground">
          GitHub MCP is not configured on this deployment. The app needs a read-only GitHub App before students can connect.
        </p>
      ) : !githubStatus.connected ? (
        <>
          <p className="mt-2 text-xs leading-relaxed text-muted-foreground">
            Connect the official GitHub MCP and approve only the repositories CareerPilot may inspect.
          </p>
          <button
            type="button"
            onClick={onConnect}
            disabled={githubWorking}
            className="mt-3 rounded-lg bg-primary hover:hover:px-3 py-1.5 text-xs font-bold text-primary-foreground transition cursor-pointer disabled:opacity-40"
          >
            {githubWorking ? 'Opening GitHub...' : 'Connect GitHub'}
          </button>
        </>
      ) : (
        <>
          <div className="mt-2 flex items-center justify-between gap-2">
            <p className="text-xs text-emerald-700">Connected as {githubStatus.account_login}</p>
            <button
              type="button"
              onClick={onDisconnect}
              className="text-[11px] font-bold text-rose-700 hover:underline cursor-pointer"
            >
              Disconnect
            </button>
          </div>
          <div className="mt-3 max-h-40 space-y-1 overflow-y-auto">
            {repositories.map((repository) => (
              <label
                key={repository.full_name}
                className="flex cursor-pointer items-start gap-2 rounded-lg p-2 hover:bg-muted transition"
              >
                <input
                  type="checkbox"
                  checked={selectedRepositories.includes(repository.full_name)}
                  onChange={() => onToggleRepository(repository.full_name)}
                  className="mt-0.5 accent-cyan-500"
                />
                <span className="min-w-0">
                  <span className="block truncate text-xs font-bold text-foreground">{repository.full_name}</span>
                  <span className="block truncate text-[11px] text-muted-foreground">
                    {repository.private ? 'Private, approved' : 'Public'}
                  </span>
                </span>
              </label>
            ))}
          </div>
          <button
            type="button"
            onClick={onSearchEvidence}
            disabled={selectedRepositories.length === 0 || githubWorking}
            className="mt-3 inline-flex items-center gap-2 rounded-lg bg-primary hover:hover:px-3 py-1.5 text-xs font-bold text-primary-foreground transition cursor-pointer disabled:opacity-40"
          >
            {githubWorking && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
            Check selected projects
          </button>
        </>
      )}
    </div>

    {githubProjects.length > 0 && (
      <div className="mt-4 space-y-3">
        {githubProjects.map((project) => (
          <GitHubProjectCard
            key={project.evidence_id || project.url}
            project={project}
            disabled={githubWorking}
            onApprove={onApproveProject}
          />
        ))}
      </div>
    )}

    <div className="mt-4 space-y-3">
      {version?.project_suggestions?.map((suggestion) => (
        <article key={suggestion.title} className="rounded-xl border border-amber-200 bg-amber-500/[0.05] p-4">
          <p className="flex items-center gap-1.5 text-xs font-bold text-amber-700">
            <TriangleAlert className="h-3.5 w-3.5" /> Future project · not resume evidence
          </p>
          <h3 className="mt-2 text-sm font-bold text-foreground">{suggestion.title}</h3>
          <p className="mt-1 text-xs leading-relaxed text-foreground">{suggestion.description}</p>
        </article>
      ))}
      {(version?.project_suggestions?.length || 0) === 0 && (
        <p className="text-xs leading-relaxed text-muted-foreground">No future project suggestion is needed for the detected skills.</p>
      )}
    </div>
  </StudioCard>
);

const GitHubProjectCard = ({ project, disabled, onApprove }) => {
  const [draft, setDraft] = useState(() => initialEvidenceDraft(project));
  const approved = project.approval_status === 'approved';

  const toggleSkill = (skill) => {
    setDraft((current) => ({
      ...current,
      selectedSkills: current.selectedSkills.includes(skill)
        ? current.selectedSkills.filter((item) => item !== skill)
        : [...current.selectedSkills, skill],
    }));
  };

  return (
    <article className="rounded-xl border border-border bg-muted p-4">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <p className="text-xs font-bold text-primary">Existing GitHub project</p>
          <a
            href={project.url}
            target="_blank"
            rel="noreferrer"
            className="mt-1 block text-sm font-bold text-foreground hover:underline"
          >
            {project.name}
          </a>
        </div>
        <span className="rounded-full bg-muted border border-border px-2.5 py-0.5 text-[10px] font-bold uppercase tracking-wider text-foreground">
          {approved ? 'Draft created' : 'Needs confirmation'}
        </span>
      </div>
      <p className="mt-2 text-xs leading-relaxed text-foreground">{project.reason}</p>

      {!approved && (
        <div className="mt-4 space-y-3 border-t border-border pt-4">
          <fieldset>
            <legend className="text-[11px] font-bold uppercase tracking-wider text-muted-foreground">
              Skills this repository supports
            </legend>
            <div className="mt-2 flex flex-wrap gap-2">
              {project.matching_skills.map((skill) => (
                <label
                  key={skill}
                  className="flex cursor-pointer items-center gap-1.5 rounded-full border border-border bg-muted px-2.5 py-1 text-[11px] font-bold text-foreground"
                >
                  <input
                    type="checkbox"
                    checked={draft.selectedSkills.includes(skill)}
                    onChange={() => toggleSkill(skill)}
                    className="accent-cyan-500"
                  />
                  {skill}
                </label>
              ))}
            </div>
          </fieldset>

          <label className="block text-[11px] font-bold text-muted-foreground">
            What did you personally contribute?
            <textarea
              value={draft.contribution}
              onChange={(event) => setDraft((current) => ({ ...current, contribution: event.target.value }))}
              rows={2}
              placeholder="Example: I designed the API routes and wrote the integration tests."
              className="mt-1.5 w-full rounded-lg border border-border bg-muted px-3 py-2 text-xs text-foreground outline-none focus:border-primary"
            />
          </label>

          <label className="block text-[11px] font-bold text-muted-foreground">
            Resume wording you want to propose
            <textarea
              value={draft.wording}
              onChange={(event) => setDraft((current) => ({ ...current, wording: event.target.value }))}
              rows={2}
              placeholder={`Example: Built the authentication flow for ${project.name} using ${project.matching_skills.join(' and ')}.`}
              className="mt-1.5 w-full rounded-lg border border-border bg-muted px-3 py-2 text-xs text-foreground outline-none focus:border-primary"
            />
          </label>

          <label className="block text-[11px] font-bold text-muted-foreground">
            Outcome or result (optional)
            <input
              value={draft.outcome}
              onChange={(event) => setDraft((current) => ({ ...current, outcome: event.target.value }))}
              placeholder="Only add a result you can explain in an interview."
              className="mt-1.5 w-full rounded-lg border border-border bg-muted px-3 py-2 text-xs text-foreground outline-none focus:border-primary"
            />
          </label>

          <label className="flex items-start gap-2 rounded-lg bg-muted border border-border p-3 text-[11px] leading-relaxed text-foreground">
            <input
              type="checkbox"
              checked={draft.confirmed}
              onChange={(event) => setDraft((current) => ({ ...current, confirmed: event.target.checked }))}
              className="mt-0.5 accent-cyan-500"
            />
            I confirm this describes my own work and I can discuss it in an interview.
          </label>

          <button
            type="button"
            onClick={() => onApprove(project, draft)}
            disabled={disabled || !draft.confirmed || draft.selectedSkills.length === 0 || !draft.contribution.trim() || !draft.wording.trim()}
            className="rounded-lg bg-primary hover:hover:px-3 py-2 text-xs font-bold text-primary-foreground transition cursor-pointer disabled:opacity-40 disabled:cursor-not-allowed"
          >
            Create reviewable resume suggestion
          </button>
        </div>
      )}

      {approved && (
        <p className="mt-3 text-xs leading-relaxed text-muted-foreground">
          A new draft is open in Resume Studio. Review and accept or reject its line before downloading.
        </p>
      )}
    </article>
  );
};

const ChangeReview = ({ version, decisions, working, hasDraftEdits, onDecision, onApprove }) => {
  const changes = version.changes || [];
  const progress = reviewProgress(changes, decisions);

  if (version.approval_status === 'approved') {
    return (
      <section className="rounded-2xl border border-emerald-200 bg-emerald-500/[0.08] px-5 py-4">
        <p className="flex items-center gap-2 text-sm font-bold text-emerald-700">
          <Check className="h-4 w-4 text-emerald-700" /> Approved version locked
        </p>
        <p className="mt-1 text-xs leading-relaxed text-foreground">
          The reviewed content is saved as an approved version and is ready for export.
        </p>
      </section>
    );
  }

  return (
    <StudioCard variant="default" className="p-5 sm:p-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-start">
        <div>
          <p className="text-xs font-bold uppercase tracking-wider text-primary">Change review</p>
          <h2 className="mt-1 text-lg font-bold text-foreground">Decide what reaches the approved resume</h2>
          <p className="mt-1 text-xs text-muted-foreground">
            {progress.reviewed} of {progress.total} changes reviewed. Rejected changes keep the previous wording.
          </p>
        </div>
        <button
          type="button"
          onClick={onApprove}
          disabled={!progress.complete || working || hasDraftEdits}
          className="inline-flex items-center justify-center gap-2 rounded-xl bg-primary hover:hover:px-4 py-2.5 text-xs sm:text-sm font-bold text-primary-foreground transition cursor-pointer disabled:opacity-40 disabled:cursor-not-allowed"
        >
          {working ? <Loader2 className="h-4 w-4 animate-spin" /> : <Check className="h-4 w-4" />}
          Create approved version
        </button>
      </div>

      {changes.length === 0 ? (
        <p className="mt-5 border-t border-border pt-5 text-sm text-muted-foreground">
          No wording changed. Approve this analysis to unlock an export linked to the JD.
        </p>
      ) : (
        <ol className="mt-6 divide-y divide-[#1F2937] border-y border-border">
          {changes.map((change, index) => (
            <li key={change.id} className="grid gap-4 py-5 lg:grid-cols-[3rem_1fr_auto] lg:items-start">
              <span className="text-xs font-bold text-muted-foreground">{String(index + 1).padStart(2, '0')}</span>
              <div className="space-y-3">
                {change.before_lines.length > 0 && <DiffBlock label="Before" lines={change.before_lines} tone="removed" />}
                {change.after_lines.length > 0 && <DiffBlock label="Proposed" lines={change.after_lines} tone="added" />}
              </div>
              <div className="flex gap-2 lg:justify-end">
                <button
                  type="button"
                  onClick={() => onDecision(change.id, 'accepted')}
                  className={cn(
                    'inline-flex items-center gap-1.5 rounded-lg border px-3 py-2 text-xs font-bold transition cursor-pointer',
                    decisions[change.id] === 'accepted'
                      ? 'border-emerald-200 bg-emerald-50 text-emerald-700'
                      : 'border-border bg-muted text-foreground hover:bg-accent'
                  )}
                >
                  <Check className="h-3.5 w-3.5" /> Accept
                </button>
                <button
                  type="button"
                  onClick={() => onDecision(change.id, 'rejected')}
                  className={cn(
                    'inline-flex items-center gap-1.5 rounded-lg border px-3 py-2 text-xs font-bold transition cursor-pointer',
                    decisions[change.id] === 'rejected'
                      ? 'border-rose-200 bg-rose-50 text-rose-700'
                      : 'border-border bg-muted text-foreground hover:bg-accent'
                  )}
                >
                  <X className="h-3.5 w-3.5" /> Keep before
                </button>
              </div>
            </li>
          ))}
        </ol>
      )}
    </StudioCard>
  );
};

const DiffBlock = ({ label, lines, tone }) => (
  <div>
    <p className="text-[10px] font-bold uppercase tracking-wider text-muted-foreground">{label}</p>
    <div
      className={cn(
        'mt-1 border-l-2 px-3 py-2 text-xs leading-relaxed font-mono rounded-r-lg',
        tone === 'added'
          ? 'border-emerald-400 bg-emerald-50 text-emerald-700'
          : 'border-rose-400 bg-rose-50 text-rose-700 line-through'
      )}
    >
      {lines.map((line, index) => (
        <p key={`${line}-${index}`}>{line || 'Blank line'}</p>
      ))}
    </div>
  </div>
);

const ResumeStudio = () => {
  const [searchParams] = useSearchParams();
  const requestedJobId = searchParams.get('job');
  const [resumes, setResumes] = useState([]);
  const [jobs, setJobs] = useState([]);
  const [versions, setVersions] = useState([]);
  const [resumeId, setResumeId] = useState('');
  const [jobId, setJobId] = useState('');
  const [jobDescription, setJobDescription] = useState('');
  const [activeVersion, setActiveVersion] = useState(null);
  const [instruction, setInstruction] = useState('');
  const [changeDecisions, setChangeDecisions] = useState({});
  const [loading, setLoading] = useState(true);
  const [working, setWorking] = useState(false);
  const [error, setError] = useState('');
  const [githubStatus, setGithubStatus] = useState({ configured: false, connected: false });
  const [repositories, setRepositories] = useState([]);
  const [selectedRepositories, setSelectedRepositories] = useState([]);
  const [githubProjects, setGithubProjects] = useState([]);
  const [githubWorking, setGithubWorking] = useState(false);
  const [editorContent, setEditorContent] = useState('');
  const [isEnhancing, setIsEnhancing] = useState(false);
  const [enhanceFeedback, setEnhanceFeedback] = useState('');
  const [isDownloadingPdf, setIsDownloadingPdf] = useState(false);

  const [deckView, setDeckView] = useState('split');
  const [reviewState, setReviewState] = useState(null);
  const [reviewAttempt, setReviewAttempt] = useState(0);

  const hasDraftEdits = !!activeVersion && activeVersion.content !== editorContent;
  const effectiveJobDesc = activeVersion?.job_description || '';
  const reviewKey = JSON.stringify([editorContent, effectiveJobDesc, reviewAttempt]);
  const currentReview = reviewState?.key === reviewKey ? reviewState : null;
  const isScoringLive = Boolean(editorContent.trim()) && !currentReview;

  const shouldReduceMotion = useReducedMotion();

  useEffect(() => {
    let active = true;

    const loadWorkspace = async () => {
      try {
        const [resumeData, jobData, versionData, githubData] = await Promise.all([
          getAllResumes(),
          getAllJobs(),
          getResumeVersions(),
          getGitHubStatus(),
        ]);
        if (!active) return;

        setResumes(resumeData);
        setJobs(jobData);
        setVersions(versionData);
        setResumeId(resumeData[0]?.id || '');
        setActiveVersion(versionData[0] || null);
        if (requestedJobId && jobData.some((job) => job.id === requestedJobId)) {
          setJobId(requestedJobId);
        }
        setGithubStatus(githubData);
        if (githubData.connected) {
          const repositoryData = await getGitHubRepositories();
          if (active) setRepositories(repositoryData);
        }
      } catch {
        if (active) setError('Resume Studio could not load your workspace.');
      } finally {
        if (active) setLoading(false);
      }
    };

    loadWorkspace();
    return () => {
      active = false;
    };
  }, [requestedJobId]);

  useEffect(() => {
    const decisions = {};
    for (const change of activeVersion?.changes || []) {
      if (change.status === 'accepted' || change.status === 'rejected') {
        decisions[change.id] = change.status;
      }
    }
    setChangeDecisions(decisions);
  }, [activeVersion?.id, activeVersion?.changes]);

  useEffect(() => {
    setEditorContent(activeVersion?.content || '');
  }, [activeVersion?.id, activeVersion?.content]);

  useEffect(() => {
    if (!editorContent.trim()) return;

    const controller = new AbortController();
    const timer = setTimeout(async () => {
      try {
        const data = await reviewResumeEvidence({
          resume_text: editorContent,
          job_description: effectiveJobDesc,
        }, controller.signal);
        if (!controller.signal.aborted) setReviewState({ key: reviewKey, data });
      } catch {
        if (!controller.signal.aborted) {
          const error = editorContent.length > 50_000 || effectiveJobDesc.length > 50_000
            ? 'Keep the resume and job description within 50,000 characters each.'
            : 'CareerPilot could not review this draft.';
          setReviewState({ key: reviewKey, error });
        }
      }
    }, 400);

    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [editorContent, effectiveJobDesc, reviewKey]);

  const runAnalysis = async () => {
    if (!resumeId || (!jobId && !jobDescription.trim())) return;
    setWorking(true);
    setError('');

    try {
      const version = await analyzeResumeForJob({
        resume_id: resumeId,
        job_id: jobId || null,
        job_description: jobId ? null : (jobDescription.trim() || null),
      });
      setActiveVersion(version);
      setEditorContent(version.content);
      setVersions((current) => [version, ...current]);
    } catch (analysisError) {
      setError(analysisError.response?.data?.detail || 'The resume could not be analyzed.');
    } finally {
      setWorking(false);
    }
  };

  const persistDraft = async () => {
    if (!hasDraftEdits || !editorContent.trim() || working) return;
    setWorking(true);
    setError('');

    try {
      const version = await saveResumeDraft(activeVersion.id, editorContent);
      setActiveVersion(version);
      setEditorContent(version.content);
      setVersions((current) => [version, ...current.filter(({ id }) => id !== version.id)]);
    } catch {
      setError(editorContent.length > 50_000
        ? 'Keep the resume within 50,000 characters before saving.'
        : 'CareerPilot could not save your draft. Your edits are still here.');
    } finally {
      setWorking(false);
    }
  };

  const applyPrompt = async () => {
    if (!activeVersion || hasDraftEdits || !instruction.trim()) return;
    setWorking(true);
    setError('');

    try {
      const version = await promptResumeVersion(activeVersion.id, instruction.trim());
      setActiveVersion(version);
      setEditorContent(version.content);
      setVersions((current) => [version, ...current]);
      setInstruction('');
    } catch (promptError) {
      setError(promptError.response?.data?.detail || 'That edit could not be applied.');
    } finally {
      setWorking(false);
    }
  };

  const downloadVersion = async () => {
    if (!activeVersion) return;
    setError('');
    try {
      const fileBlob = await downloadResumeVersion(activeVersion.id);
      const url = URL.createObjectURL(fileBlob);
      const link = window.document.createElement('a');
      link.href = url;
      link.download = activeVersion.template_mode === 'same_docx_template' ? 'careerpilot-tailored-resume.docx' : 'careerpilot-tailored-resume.pdf';
      link.click();
      URL.revokeObjectURL(url);
    } catch (downloadError) {
      setError(downloadError.response?.data?.detail || 'The approved resume could not be downloaded.');
    }
  };

  const handleDirectPdfDownload = async () => {
    const textToExport = editorContent;
    if (!textToExport.trim()) return;

    setIsDownloadingPdf(true);
    setError('');
    try {
      const firstLine = textToExport.trim().split('\n')[0]?.trim() || 'Candidate';
      const candidateName = firstLine.replace(/[^a-zA-Z0-9\s_-]/g, '').trim() || 'Candidate';
      const fileBlob = await exportPdfDirect({
        resume_text: textToExport,
        candidate_name: candidateName,
      });
      const url = URL.createObjectURL(fileBlob);
      const link = window.document.createElement('a');
      const safeName = candidateName.replace(/[^a-zA-Z0-9_-]/g, '_').replace(/^_+|_+$/g, '') || 'Candidate';
      link.href = url;
      link.download = `${safeName}_ATS_Resume.pdf`;
      link.click();
      URL.revokeObjectURL(url);
    } catch (downloadError) {
      setError(downloadError.response?.data?.detail || 'The draft PDF could not be generated.');
    } finally {
      setIsDownloadingPdf(false);
    }
  };

  const handleEnhanceBullet = async (textarea) => {
    if (!textarea) return;
    const start = textarea.selectionStart;
    const end = textarea.selectionEnd;
    const text = editorContent;

    let targetBullet = '';
    let replaceStart = start;
    let replaceEnd = end;

    if (start !== end) {
      targetBullet = text.substring(start, end).trim();
    } else {
      const lineStart = text.lastIndexOf('\n', start - 1) + 1;
      let lineEnd = text.indexOf('\n', start);
      if (lineEnd === -1) lineEnd = text.length;
      targetBullet = text.substring(lineStart, lineEnd).trim();
      replaceStart = lineStart;
      replaceEnd = lineEnd;
    }

    if (!targetBullet) {
      setEnhanceFeedback('Place cursor on a bullet line or highlight text to enhance.');
      setTimeout(() => setEnhanceFeedback(''), 4000);
      return;
    }

    setIsEnhancing(true);
    setEnhanceFeedback('');
    try {
      const targetRole = jobs.find((job) => job.id === jobId)?.title || '';
      const result = await enhanceBullet({ bullet: targetBullet, target_role: targetRole });
      if (result?.enhanced_bullet) {
        const lineContent = text.substring(replaceStart, replaceEnd);
        const prefixMatch = lineContent.match(/^(\s*[-*•]\s*)/);
        const prefix = prefixMatch ? prefixMatch[1] : '';
        const cleanEnhanced = result.enhanced_bullet.replace(/^[-*•]\s*/, '');
        const replacement = prefix ? `${prefix}${cleanEnhanced}` : result.enhanced_bullet;

        const updated = text.substring(0, replaceStart) + replacement + text.substring(replaceEnd);
        setEditorContent((current) => current === text ? updated : current);
        setEnhanceFeedback(result.framework_breakdown?.result || "Review the suggested wording in the draft.");
        setTimeout(() => setEnhanceFeedback(''), 4000);
      }
    } catch (err) {
      setEnhanceFeedback(err.response?.data?.detail || 'CareerPilot could not polish this bullet.');
      setTimeout(() => setEnhanceFeedback(''), 4000);
    } finally {
      setIsEnhancing(false);
    }
  };

  const decideChange = (changeId, status) => {
    setChangeDecisions((current) => ({ ...current, [changeId]: status }));
  };

  const approveVersion = async () => {
    if (!activeVersion || hasDraftEdits || activeVersion.approval_status !== 'draft') return;
    const progress = reviewProgress(activeVersion.changes || [], changeDecisions);
    if (!progress.complete) {
      setError('Accept or reject every proposed change before creating the approved version.');
      return;
    }

    setWorking(true);
    setError('');
    try {
      const approvedVersion = await reviewResumeVersion(
        activeVersion.id,
        buildReviewPayload(activeVersion.changes || [], changeDecisions),
      );
      setActiveVersion(approvedVersion);
      setVersions((current) => [approvedVersion, ...current]);
    } catch (reviewError) {
      setError(reviewError.response?.data?.detail || 'The resume review could not be saved.');
    } finally {
      setWorking(false);
    }
  };

  const startGitHubConnection = async () => {
    setGithubWorking(true);
    setError('');
    try {
      const result = await connectGitHub();
      window.location.assign(result.authorization_url);
    } catch (connectionError) {
      setError(connectionError.response?.data?.detail || 'GitHub could not be connected.');
      setGithubWorking(false);
    }
  };

  const toggleRepository = (fullName) => {
    setSelectedRepositories((current) => (
      current.includes(fullName)
        ? current.filter((name) => name !== fullName)
        : [...current, fullName].slice(0, 5)
    ));
  };

  const searchGitHubEvidence = async () => {
    if (!activeVersion || selectedRepositories.length === 0) return;
    setGithubWorking(true);
    setError('');
    try {
      const result = await findGitHubEvidence(activeVersion.id, selectedRepositories);
      setGithubProjects(result.projects);
    } catch (evidenceError) {
      setError(evidenceError.response?.data?.detail || 'GitHub evidence could not be checked.');
    } finally {
      setGithubWorking(false);
    }
  };

  const removeGitHubConnection = async () => {
    setGithubWorking(true);
    try {
      await disconnectGitHub();
      setGithubStatus((current) => ({ ...current, connected: false, account_login: null }));
      setRepositories([]);
      setSelectedRepositories([]);
      setGithubProjects([]);
    } catch {
      setError('GitHub could not be disconnected.');
    } finally {
      setGithubWorking(false);
    }
  };

  const approveProjectEvidence = async (project, draft) => {
    setGithubWorking(true);
    setError('');
    try {
      const result = await approveGitHubEvidence(
        project.evidence_id,
        buildEvidenceApprovalPayload(draft),
      );
      setActiveVersion(result.version);
      setVersions((current) => [result.version, ...current]);
      setGithubProjects((current) => current.map((item) => (
        item.evidence_id === project.evidence_id
          ? { ...item, approval_status: result.approval_status, proposal_version_id: result.version.id }
          : item
      )));
    } catch (approvalError) {
      setError(approvalError.response?.data?.detail || 'The GitHub project could not be added as a resume proposal.');
    } finally {
      setGithubWorking(false);
    }
  };

  const deckViews = [
    { id: 'split', label: 'Workspace', icon: Split },
    { id: 'candidate', label: 'Editor', icon: FileText },
    { id: 'evidence', label: 'Evidence', icon: Eye },
    { id: 'diff', label: 'Changes', icon: Code },
  ];

  if (loading) {
    return (
      <div className="grid min-h-[55vh] place-items-center">
        <Loader2 className="h-8 w-8 animate-spin text-primary" />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Studio Header */}
      <header className="flex flex-col justify-between gap-4 xl:flex-row xl:items-end">
        <div>
          <h1 className="text-3xl font-bold tracking-tight text-foreground sm:text-4xl">Resume Studio</h1>
          <p className="mt-2 max-w-2xl text-sm leading-relaxed text-foreground">
            Tailor a resume for the role, review the evidence, and save the version you want to use.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2 self-start">
          {editorContent && (
            <StudioButton
              variant="primary"
              size="md"
              onClick={handleDirectPdfDownload}
              disabled={isDownloadingPdf}
              icon={isDownloadingPdf ? null : Download}
            >
              {isDownloadingPdf ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin mr-1.5" />
                  Generating PDF...
                </>
              ) : (
                'Download draft PDF'
              )}
            </StudioButton>
          )}

          {activeVersion && (
            <StudioButton
              variant="secondary"
              size="md"
              onClick={downloadVersion}
              disabled={activeVersion.approval_status !== 'approved'}
              icon={Download}
            >
              {activeVersion.approval_status === 'approved'
                ? (activeVersion.template_mode === 'same_docx_template' ? 'Download Approved DOCX' : 'Download Approved PDF')
                : 'Review changes to unlock export'}
            </StudioButton>
          )}
        </div>
      </header>

      <AnimatePresence>
        {error && (
          <MotionDiv
            initial={shouldReduceMotion ? { opacity: 0 } : { opacity: 0, y: -10 }}
            animate={shouldReduceMotion ? { opacity: 1 } : { opacity: 1, y: 0 }}
            exit={shouldReduceMotion ? { opacity: 0 } : { opacity: 0, y: -10 }}
            className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700 flex items-center justify-between"
          >
            <div className="flex items-center gap-2">
              <TriangleAlert className="h-4 w-4 text-rose-700 shrink-0" />
              <span>{error}</span>
            </div>
            <button
              type="button"
              onClick={() => setError('')}
              className="text-rose-700 hover:text-rose-700 cursor-pointer"
            >
              <X className="h-4 w-4" />
            </button>
          </MotionDiv>
        )}
      </AnimatePresence>

      {/* Workspace Selector Card */}
      <StudioCard variant="default" className="p-5">
        <div className="grid gap-4 lg:grid-cols-3">
          <label className="space-y-1.5">
            <span className="text-xs font-bold text-foreground">Target resume draft</span>
            <select
              value={resumeId}
              onChange={(event) => setResumeId(event.target.value)}
              className="h-10 w-full rounded-xl border border-border bg-muted px-3 text-xs sm:text-sm text-foreground outline-none focus:border-primary"
            >
              <option value="">Choose a resume</option>
              {resumes.map((resume, index) => (
                <option key={resume.id} value={resume.id}>
                  Resume {index + 1}
                </option>
              ))}
            </select>
          </label>

          <label className="space-y-1.5 lg:col-span-2">
            <span className="text-xs font-bold text-foreground">Saved job posting (optional)</span>
            <select
              value={jobId}
              onChange={(event) => setJobId(event.target.value)}
              className="h-10 w-full rounded-xl border border-border bg-muted px-3 text-xs sm:text-sm text-foreground outline-none focus:border-primary"
            >
              <option value="">Paste a job description below</option>
              {jobs.map((job) => (
                <option key={job.id} value={job.id}>
                  {job.title} · {job.company}
                </option>
              ))}
            </select>
          </label>
        </div>

        <label className="mt-4 block space-y-1.5">
          <span className="text-xs font-bold text-foreground">Job description</span>
          <textarea
            value={jobDescription}
            onChange={(event) => setJobDescription(event.target.value)}
            disabled={Boolean(jobId)}
            rows={5}
            placeholder={jobId ? 'CareerPilot will use the saved job description.' : 'Paste the complete JD here...'}
            className="w-full rounded-xl border border-border bg-muted p-3 text-xs sm:text-sm text-foreground outline-none focus:border-primary disabled:opacity-60"
          />
        </label>

        <div className="mt-4 flex flex-wrap items-center gap-3">
          <StudioButton
            variant="primary"
            size="md"
            onClick={runAnalysis}
            disabled={!resumeId || (!jobId && !jobDescription.trim()) || working || hasDraftEdits}
            icon={Sparkles}
          >
            Analyze resume
          </StudioButton>

          {activeVersion && (
            <span className="text-xs text-muted-foreground">
              Active version: <span className="font-bold text-primary">v{versions.findIndex((v) => v.id === activeVersion.id) >= 0 ? versions.length - versions.findIndex((v) => v.id === activeVersion.id) : 1}</span>
            </span>
          )}
        </div>
      </StudioCard>

      {!activeVersion ? (
        <div className="rounded-2xl border border-dashed border-border bg-card px-6 py-16 text-center">
          <Sparkles className="mx-auto h-10 w-10 text-muted-foreground" />
          <h2 className="mt-4 text-base font-bold text-foreground">Start a resume review</h2>
          <p className="mx-auto mt-2 max-w-md text-xs sm:text-sm leading-relaxed text-muted-foreground">
            Choose a resume and select a saved job or paste its description.
          </p>
        </div>
      ) : (
        <div className="space-y-6">
          {/* Deck View Mode Navigation */}
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-border bg-card p-3 sm:px-5">
            <div className="flex items-center gap-2">
              <div
                role="group"
                aria-label="Resume workspace view"
                className="inline-flex flex-wrap items-center gap-1 rounded-xl bg-canvas p-1 border border-border"
              >
                {deckViews.map((view) => {
                  const isActive = deckView === view.id;
                  const Icon = view.icon;
                  return (
                    <button
                      key={view.id}
                      type="button"
                      aria-pressed={isActive}
                      onClick={() => setDeckView(view.id)}
                      className={cn(
                        'relative px-3 py-1.5 rounded-lg text-xs font-bold transition outline-none cursor-pointer flex items-center gap-1.5',
                        isActive ? 'text-foreground font-bold' : 'text-muted-foreground hover:text-foreground'
                      )}
                    >
                      {isActive && (
                        <MotionDiv
                          layoutId="deck-view-pill"
                          className="absolute inset-0 rounded-lg bg-accent border border-blue-200 shadow-xs"
                          transition={
                            shouldReduceMotion
                              ? { duration: 0 }
                              : { type: 'spring', stiffness: 380, damping: 28 }
                          }
                        />
                      )}
                      <span className="relative z-10 flex items-center gap-1.5">
                        <Icon className="h-3.5 w-3.5" />
                        <span>{view.label}</span>
                      </span>
                    </button>
                  );
                })}
              </div>
            </div>

          </div>

          {hasDraftEdits && (
            <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-border p-4">
              <p className="text-sm text-foreground" role="status">Save your edits to include them in the approval workflow.</p>
              <div className="flex flex-wrap gap-2">
                <StudioButton variant="secondary" onClick={() => setEditorContent(activeVersion.content)} disabled={working}>Discard edits</StudioButton>
                <StudioButton onClick={persistDraft} disabled={!editorContent.trim()} loading={working}>Save draft</StudioButton>
              </div>
            </div>
          )}

          <div className={cn('grid gap-6', deckView === 'split' && 'xl:grid-cols-2')}>
            {(deckView === 'split' || deckView === 'candidate') && (
              <StudioCodeEditor
                value={editorContent}
                onChange={setEditorContent}
                onEnhanceBullet={handleEnhanceBullet}
                isEnhancing={isEnhancing}
                enhanceFeedback={enhanceFeedback}
                onPrompt={applyPrompt}
                instruction={instruction}
                setInstruction={setInstruction}
                working={working}
                hasDraftEdits={hasDraftEdits}
                onOpenDiffPreview={() => setDeckView('diff')}
                onDirectPdfDownload={handleDirectPdfDownload}
                isDownloadingPdf={isDownloadingPdf}
                isScoringLive={isScoringLive}
              />
            )}
            {(deckView === 'split' || deckView === 'evidence') && (
              <EvidenceReview
                data={currentReview?.data}
                loading={isScoringLive}
                error={currentReview?.error}
                retry={() => setReviewAttempt((attempt) => attempt + 1)}
              />
            )}
            {deckView === 'diff' && (
              <LiveDiffPreviewDeck
                originalText={activeVersion.content}
                editedText={editorContent}
                onClose={() => setDeckView('split')}
              />
            )}
          </div>

          <div className="grid gap-6 xl:grid-cols-2">
            <RequirementsPanel review={currentReview?.data} isScoringLive={isScoringLive} />
            <SuggestionsPanel
              version={activeVersion}
              githubStatus={githubStatus}
              repositories={repositories}
              selectedRepositories={selectedRepositories}
              githubProjects={githubProjects}
              githubWorking={githubWorking || hasDraftEdits}
              onConnect={startGitHubConnection}
              onToggleRepository={toggleRepository}
              onSearchEvidence={searchGitHubEvidence}
              onApproveProject={approveProjectEvidence}
              onDisconnect={removeGitHubConnection}
            />
          </div>

          {/* Change Review Section */}
          <ChangeReview
            version={activeVersion}
            decisions={changeDecisions}
            working={working}
            hasDraftEdits={hasDraftEdits}
            onDecision={decideChange}
            onApprove={approveVersion}
          />
        </div>
      )}

      {/* Version History Footer */}
      {versions.length > 0 && (
        <StudioCard variant="default" className="p-5">
          <div className="flex items-center gap-2">
            <FileClock className="h-4 w-4 text-primary" />
            <h2 className="text-sm font-bold text-foreground">Version history</h2>
          </div>
          <div className="mt-3 flex flex-wrap gap-2">
            {versions.map((version, index) => (
              <button
                key={version.id}
                type="button"
                disabled={working || hasDraftEdits}
                onClick={() => setActiveVersion(version)}
                className={cn(
                  'rounded-lg border px-3 py-2 text-xs font-bold transition cursor-pointer',
                  activeVersion?.id === version.id
                    ? 'border-blue-200 bg-accent text-primary'
                    : 'border-border bg-muted text-foreground hover:bg-accent'
                )}
              >
                Version {versions.length - index} · {new Date(version.created_at).toLocaleDateString('en-IN')}
              </button>
            ))}
          </div>
        </StudioCard>
      )}
    </div>
  );
};

export default ResumeStudio;
