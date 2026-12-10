import { useEffect, useMemo, useRef, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { AnimatePresence, motion, useReducedMotion } from 'framer-motion';
import {
  AlertTriangle,
  ArrowRight,
  ArrowUpRight,
  BookOpenCheck,
  Check,
  CheckCircle2,
  Clock,
  Code2,
  Copy,
  ExternalLink,
  FileCode,
  Github,
  Layers,
  Loader2,
  Play,
  RefreshCw,
  ShieldCheck,
  Sparkles,
  Terminal,
  X,
  Zap,
} from 'lucide-react';

import {
  completeGrowthPriority,
  getGrowthPlan,
  getSkillBlueprint,
  refreshGrowthPlan,
  verifyGitHubRepo,
} from '../services/api';
import {
  StudioBadge,
  StudioButton,
  StudioCard,
  StudioMotionDrawer,
} from '../components/studio/StudioPrimitives';
import { cn } from '../lib/utils';
import { apiErrorMessage } from '../app/api-errors';

const MotionDiv = motion.div;

/* Syntax Highlighting for Blueprint Code Snippets */
const SyntaxHighlightedCode = ({ code = '' }) => {
  const lines = useMemo(() => code.split('\n'), [code]);

  return (
    <div className="table w-full border-collapse">
      {lines.map((line, lineIdx) => {
        const trimmed = line.trim();
        const isComment =
          trimmed.startsWith('#') || trimmed.startsWith('//') || trimmed.startsWith('--');

        if (isComment) {
          return (
            <div key={lineIdx} className="table-row">
              <span className="table-cell select-none pr-4 text-right text-muted-foreground font-mono text-xs w-8">
                {lineIdx + 1}
              </span>
              <span className="table-cell font-mono text-xs text-muted-foreground italic whitespace-pre">
                {line}
              </span>
            </div>
          );
        }

        const tokenRegex =
          /(".*?"|'.*?'|\b(?:FROM|WORKDIR|RUN|COPY|USER|EXPOSE|ENTRYPOINT|CMD|ENV|ARG|AS|SELECT|INSERT|UPDATE|DELETE|JOIN|WHERE|CREATE|INDEX|TABLE|def|class|import|from|return|async|await|with|try|except|for|in|if|else|elif|const|let|var|function|git|docker|npm)\b|\b\d+\b|[^\s"'\w]+|\s+|\w+)/g;
        const tokens = line.match(tokenRegex) || [line];

        return (
          <div key={lineIdx} className="table-row">
            <span className="table-cell select-none pr-4 text-right text-muted-foreground font-mono text-xs w-8">
              {lineIdx + 1}
            </span>
            <span className="table-cell font-mono text-xs whitespace-pre">
              {tokens.map((token, tokenIdx) => {
                if (/^["'].*["']$/.test(token)) {
                  return (
                    <span key={tokenIdx} className="text-emerald-700 font-semibold">
                      {token}
                    </span>
                  );
                }
                if (
                  /^(?:FROM|WORKDIR|RUN|COPY|USER|EXPOSE|ENTRYPOINT|CMD|ENV|ARG|AS|SELECT|INSERT|UPDATE|DELETE|JOIN|WHERE|CREATE|INDEX|TABLE|def|class|import|from|return|async|await|with|try|except|for|in|if|else|elif|const|let|var|function|git|docker|npm)$/.test(
                    token
                  )
                ) {
                  return (
                    <span key={tokenIdx} className="text-primary font-bold">
                      {token}
                    </span>
                  );
                }
                if (/^\d+$/.test(token)) {
                  return (
                    <span key={tokenIdx} className="text-amber-700">
                      {token}
                    </span>
                  );
                }
                if (/^[{}()[\].,;:]+$/.test(token)) {
                  return (
                    <span key={tokenIdx} className="text-muted-foreground">
                      {token}
                    </span>
                  );
                }
                return (
                  <span key={tokenIdx} className="text-foreground">
                    {token}
                  </span>
                );
              })}
            </span>
          </div>
        );
      })}
    </div>
  );
};

/* Blueprint Slide-Over Drawer */
const BlueprintDrawer = ({ skill, isOpen, onClose }) => {
  const [blueprint, setBlueprint] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [copiedSnippet, setCopiedSnippet] = useState(false);

  useEffect(() => {
    if (!skill || !isOpen) return;

    let active = true;
    const fetchBlueprint = async () => {
      setLoading(true);
      setError('');
      try {
        const data = await getSkillBlueprint(skill);
        if (active) setBlueprint(data);
      } catch {
        if (active) setError(`No curated 48-hour blueprint available for '${skill}' yet.`);
      } finally {
        if (active) setLoading(false);
      }
    };
    fetchBlueprint();
    return () => {
      active = false;
    };
  }, [skill, isOpen]);

  const copySnippet = () => {
    if (blueprint?.starter_snippet) {
      navigator.clipboard.writeText(blueprint.starter_snippet);
      setCopiedSnippet(true);
      setTimeout(() => setCopiedSnippet(false), 2000);
    }
  };


  return (
    <StudioMotionDrawer
      isOpen={isOpen}
      onClose={onClose}
      size="xl"
      title={`48-Hour Sprint Blueprint: ${skill || ''}`}
      description="Project steps, example files, and a prompt to document your own work."
    >
      {loading ? (
        <div className="grid min-h-[40vh] place-items-center">
          <div className="flex flex-col items-center gap-3">
            <Loader2 className="h-7 w-7 animate-spin text-primary" />
            <p className="font-mono text-xs text-muted-foreground">Loading blueprint manifest...</p>
          </div>
        </div>
      ) : error ? (
        <div className="rounded-xl border border-amber-200 bg-amber-50 p-5 text-sm text-amber-700">
          <div className="flex items-center gap-2 font-bold">
            <AlertTriangle className="h-4 w-4 text-amber-700" />
            <span>Curated Blueprint Notice</span>
          </div>
          <p className="mt-2 text-xs leading-relaxed text-amber-700">{error}</p>
        </div>
      ) : blueprint ? (
        <div className="space-y-6">
          {/* Header Card */}
          <div className="rounded-2xl border border-border bg-muted p-5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <StudioBadge variant="cyan" size="sm">
                48-Hour Implementation Target
              </StudioBadge>
              <span className="font-mono text-xs text-muted-foreground">
                {blueprint.required_files?.length || 0} Checklist entries
              </span>
            </div>
            <h3 className="mt-3 text-xl font-bold text-foreground">{blueprint.title}</h3>
            <p className="mt-2 text-xs leading-relaxed text-foreground">{blueprint.summary}</p>
          </div>

          {/* Required Repository Files Manifest */}
          <div className="rounded-2xl border border-border bg-card p-5 space-y-3">
            <div className="flex items-center gap-2">
              <FileCode className="h-4 w-4 text-primary" />
              <h4 className="text-xs font-mono font-bold uppercase tracking-wider text-foreground">
                Required Repository Files Manifest
              </h4>
            </div>
            <p className="text-xs text-muted-foreground">
              These names can help make your project easy to review:
            </p>
            <div className="flex flex-wrap gap-2 pt-1">
              {blueprint.required_files.map((file) => (
                <span
                  key={file}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-border bg-muted px-3 py-1.5 font-mono text-xs text-foreground shadow-xs"
                >
                  <Check className="h-3.5 w-3.5 text-emerald-700" />
                  <span>{file}</span>
                </span>
              ))}
            </div>
          </div>

          {/* Sequential Implementation Steps */}
          <div className="rounded-2xl border border-border bg-card p-5 space-y-3">
            <div className="flex items-center gap-2">
              <Layers className="h-4 w-4 text-purple-700" />
              <h4 className="text-xs font-mono font-bold uppercase tracking-wider text-foreground">
                Sequential Implementation Roadmap
              </h4>
            </div>
            <ol className="space-y-2.5 pt-1">
              {blueprint.steps.map((step, idx) => (
                <li
                  key={idx}
                  className="flex items-start gap-3 rounded-xl border border-border bg-muted p-3 text-xs leading-relaxed text-foreground"
                >
                  <span className="grid h-5 w-5 shrink-0 place-items-center rounded-lg bg-accent font-mono text-xs font-bold text-primary border border-blue-200">
                    {idx + 1}
                  </span>
                  <span>{step}</span>
                </li>
              ))}
            </ol>
          </div>

          {/* Starter Code Snippet with Syntax Highlighting */}
          {blueprint.starter_snippet && (
            <div className="space-y-2">
              <div className="flex items-center justify-between">
                <span className="text-xs font-mono font-bold uppercase tracking-wider text-foreground flex items-center gap-1.5">
                  <Terminal className="h-3.5 w-3.5 text-emerald-700" />
                  Reference Architecture Starter Snippet
                </span>
                <button
                  type="button"
                  onClick={copySnippet}
                  className="inline-flex items-center gap-1 rounded-md border border-border bg-muted px-2.5 py-1 text-xs font-bold text-foreground hover:bg-muted transition cursor-pointer"
                >
                  {copiedSnippet ? (
                    <>
                      <Check className="h-3.5 w-3.5 text-emerald-700" /> Copied Snippet
                    </>
                  ) : (
                    <>
                      <Copy className="h-3.5 w-3.5 text-muted-foreground" /> Copy Code
                    </>
                  )}
                </button>
              </div>

              {/* Terminal Code Box */}
              <div className="overflow-hidden rounded-xl border border-border bg-muted shadow-sm">
                <div className="flex items-center justify-between border-b border-border bg-muted px-4 py-2 text-[11px] font-mono text-muted-foreground">
                  <div className="flex items-center gap-2">
                    <span className="h-2.5 w-2.5 rounded-full bg-rose-50" />
                    <span className="h-2.5 w-2.5 rounded-full bg-amber-50" />
                    <span className="h-2.5 w-2.5 rounded-full bg-emerald-50" />
                    <span className="ml-2 text-muted-foreground">starter-template</span>
                  </div>
                  <span className="text-[10px] text-muted-foreground">UTF-8</span>
                </div>
                <div className="max-h-72 overflow-x-auto p-4">
                  <SyntaxHighlightedCode code={blueprint.starter_snippet} />
                </div>
              </div>
            </div>
          )}

          {blueprint.suggested_bullet && (
            <section className="rounded-2xl border border-border p-4">
              <h3 className="text-sm font-semibold text-foreground">Document your project</h3>
              <p className="mt-2 text-sm text-foreground">{blueprint.suggested_bullet}</p>
            </section>
          )}
        </div>
      ) : null}
    </StudioMotionDrawer>
  );
};

const RepositoryCheck = ({ loading, result }) => (
  <section className="rounded-xl border border-border p-4 text-sm">
    <h3 className="font-semibold text-foreground">Public GitHub file check</h3>
    {loading ? (
      <p role="status" className="mt-2 text-muted-foreground">Fetching the repository?s root entries...</p>
    ) : result ? (
      <div className="mt-2 space-y-2">
        <p className={result.verified ? 'text-emerald-700' : 'text-muted-foreground'}>
          {result.verified ? 'Matching file or folder names found' : 'No matching files reported'}
        </p>
        <ul className="list-inside list-disc space-y-1 text-foreground">
          {result.reasons.map((reason) => <li key={reason}>{reason}</li>)}
        </ul>
        {result.matched_files?.length > 0 && (
          <ul className="flex flex-wrap gap-2" aria-label="Matching repository entries">
            {result.matched_files.map((file) => (
              <li key={file} className="rounded-lg border border-border px-2 py-1 font-mono text-xs text-foreground">{file}</li>
            ))}
          </ul>
        )}
      </div>
    ) : null}
  </section>
);

/* Quick Workbench for Skills passed from URL params but not in top 3 priorities */
const QuickSkillWorkbench = ({ skill, onOpenBlueprint }) => {
  const [blueprint, setBlueprint] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    const fetchQuick = async () => {
      try {
        const data = await getSkillBlueprint(skill);
        if (active) setBlueprint(data);
      } catch {
        // blueprint optional
      } finally {
        if (active) setLoading(false);
      }
    };
    fetchQuick();
    return () => {
      active = false;
    };
  }, [skill]);

  return (
    <StudioCard
      variant="elevated"
      glow="cyan"
      className="p-5 border-blue-200 from-[#171F2C] to-[#0F141C]"
    >
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <div className="grid h-10 w-10 place-items-center rounded-xl bg-accent text-primary border border-blue-200">
            <Zap className="h-5 w-5" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <span className="text-xs font-mono font-bold uppercase tracking-wider text-primary">
                Targeted Sprint Skill
              </span>
              <StudioBadge variant="cyan" size="xs">
                Autopsy Recovery
              </StudioBadge>
            </div>
            <h3 className="text-lg font-bold text-foreground">{skill}</h3>
          </div>
        </div>

        <StudioButton
          variant="primary"
          size="sm"
          icon={Code2}
          onClick={() => onOpenBlueprint(skill)}
        >
          Open 48h Blueprint Workbench
        </StudioButton>
      </div>

      {blueprint && !loading && (
        <div className="mt-4 pt-3 border-t border-border text-xs text-foreground">
          <p className="font-semibold text-foreground">{blueprint.title}</p>
          <p className="mt-1 text-muted-foreground">{blueprint.summary}</p>
        </div>
      )}
    </StudioCard>
  );
};

/* MAIN GROWTH WORKBENCH COMPONENT */
const Growth = () => {
  const [searchParams] = useSearchParams();
  const [plan, setPlan] = useState({ priorities: [], evidence_source_count: 0 });
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState('');
  const [completionDrafts, setCompletionDrafts] = useState({});
  const [completingId, setCompletingId] = useState(null);
  const [verifyingId, setVerifyingId] = useState(null);
  const [verificationResults, setVerificationResults] = useState({});
  const [activeBlueprintSkill, setActiveBlueprintSkill] = useState(null);
  const [highlightedSkill, setHighlightedSkill] = useState('');

  const priorityRefs = useRef({});

  const shouldReduceMotion = useReducedMotion();

  // Handle URL skill query parameter: ?skill=...
  useEffect(() => {
    const skillParam = searchParams.get('skill');
    if (skillParam) {
      setHighlightedSkill(skillParam);
    }
  }, [searchParams]);

  // Load growth plan from API
  useEffect(() => {
    let active = true;

    const loadGrowthPlan = async () => {
      setLoading(true);
      try {
        const data = await getGrowthPlan();
        if (active) setPlan(data);
      } catch {
        if (active) setError('Your evidence-based growth plan could not be loaded.');
      } finally {
        if (active) setLoading(false);
      }
    };

    loadGrowthPlan();
    return () => {
      active = false;
    };
  }, []);

  // Auto-scroll to matching skill card when priorities are loaded or URL changes
  useEffect(() => {
    if (!highlightedSkill || plan.priorities.length === 0) return;

    const matchingPriority = plan.priorities.find(
      (p) => p.skill.toLowerCase() === highlightedSkill.toLowerCase()
    );

    if (matchingPriority) {
      const targetElement = priorityRefs.current[matchingPriority.id];
      if (targetElement) {
        targetElement.scrollIntoView({
          behavior: shouldReduceMotion ? 'auto' : 'smooth',
          block: 'center',
        });
      }
    }
  }, [highlightedSkill, plan.priorities, shouldReduceMotion]);

  const updateCompletionDraft = (priorityId, field, value) => {
    setCompletionDrafts((current) => ({
      ...current,
      [priorityId]: {
        evidenceUrl: '',
        externalConfirmation: false,
        ...current[priorityId],
        [field]: value,
      },
    }));
  };

  const refreshPlan = async () => {
    setRefreshing(true);
    setError('');
    try {
      setPlan(await refreshGrowthPlan());
    } catch (refreshError) {
      setError(apiErrorMessage(refreshError, 'Your Growth plan could not be refreshed.'));
    } finally {
      setRefreshing(false);
    }
  };

  const handleVerifyRepo = async (priority) => {
    const draft = completionDrafts[priority.id] || { evidenceUrl: '' };
    const url = draft.evidenceUrl.trim();
    if (!url) {
      setError('Enter a public GitHub repository URL before verifying.');
      return;
    }

    setVerifyingId(priority.id);
    setError('');
    try {
      const result = await verifyGitHubRepo(url, priority.skill);
      setVerificationResults((current) => ({
        ...current,
        [priority.id]: { result, url },
      }));
    } catch (verifyErr) {
      setError(apiErrorMessage(verifyErr, 'GitHub repo inspection failed.'));
    } finally {
      setVerifyingId(null);
    }
  };

  const finishPriority = async (priority) => {
    const draft = completionDrafts[priority.id] || {
      evidenceUrl: '',
      externalConfirmation: false,
    };
    setCompletingId(priority.id);
    setError('');
    try {
      const completed = await completeGrowthPriority(priority.id, {
        evidence_url: draft.evidenceUrl.trim() || null,
        external_confirmation: draft.externalConfirmation,
      });
      setPlan((current) => ({
        ...current,
        priorities: current.priorities.map((item) =>
          item.id === completed.id ? completed : item
        ),
      }));
    } catch (completionError) {
      setError(apiErrorMessage(completionError, 'This priority could not be completed.'));
    } finally {
      setCompletingId(null);
    }
  };

  const totalPriorities = plan.priorities.length;
  const completedPriorities = plan.priorities.filter((p) => p.status === 'completed').length;
  const progressPercent = totalPriorities > 0 ? Math.round((completedPriorities / totalPriorities) * 100) : 0;
  const linkedEvidenceCount = plan.priorities.filter((p) => p.status === 'completed' && p.evidence_url).length;

  const isHighlightedSkillInPriorities =
    highlightedSkill &&
    plan.priorities.some((p) => p.skill.toLowerCase() === highlightedSkill.toLowerCase());

  if (loading) {
    return (
      <div className="grid min-h-[50vh] place-items-center">
        <div className="flex flex-col items-center gap-3">
          <Loader2 className="h-8 w-8 animate-spin text-primary" />
          <p className="font-mono text-xs text-muted-foreground">
            Loading your growth plan...
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-5xl space-y-8 pb-16">
      {/* Blueprint Drawer */}
      <BlueprintDrawer
        skill={activeBlueprintSkill}
        isOpen={Boolean(activeBlueprintSkill)}
        onClose={() => setActiveBlueprintSkill(null)}
      />

      {/* Header & Mission Telemetry */}
      <header className="space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div className="space-y-1.5">
            <div className="flex items-center gap-2">
              <StudioBadge variant="cyan" size="sm">
                48-Hour Engineering Workbench
              </StudioBadge>
              <span className="font-mono text-xs text-muted-foreground">
                Evidence-Led Candidate Development
              </span>
            </div>
            <h1 className="text-3xl font-bold tracking-[-0.04em] text-foreground sm:text-4xl">
              Growth Blueprint Studio
            </h1>
            <p className="max-w-2xl text-xs leading-relaxed text-muted-foreground">
              Build unshakeable evidence for recurring requirements from jobs you genuinely
              targeted. Close technical qualifications with executable 48-hour blueprints and
              automated GitHub repo inspection.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <StudioButton variant="secondary" size="sm" icon={RefreshCw} loading={refreshing} disabled={refreshing} onClick={refreshPlan}>
              Refresh plan
            </StudioButton>
            <Link to="/profile/tailor">
              <StudioButton variant="secondary" size="sm" icon={Sparkles}>
                Resume Studio
              </StudioButton>
            </Link>
            <Link to="/jobs">
              <StudioButton variant="glass" size="sm" icon={ArrowRight}>
                Job Search
              </StudioButton>
            </Link>
          </div>
        </div>

        {/* Studio Telemetry & Verification Progress Meters */}
        {totalPriorities > 0 && (
          <StudioCard
            variant="elevated"
            className="p-5 border-border from-[#0F141C] via-[#171F2C] to-[#0F141C]"
          >
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3 items-center">
              {/* Meter 1: Overall Verification Progress */}
              <div className="space-y-1.5">
                <div className="flex items-center justify-between text-xs font-mono">
                  <span className="text-muted-foreground uppercase tracking-wider">Blueprint Completion</span>
                  <span className="font-bold text-primary">{progressPercent}%</span>
                </div>
                <div className="h-2 w-full overflow-hidden rounded-full bg-muted border border-border">
                  <MotionDiv
                    className="h-full bg-primary rounded-full"
                    initial={{ width: 0 }}
                    animate={{ width: `${progressPercent}%` }}
                    transition={
                      shouldReduceMotion ? { duration: 0 } : { duration: 0.8, ease: 'easeOut' }
                    }
                  />
                </div>
                <p className="text-[11px] text-muted-foreground font-mono">
                  {completedPriorities} of {totalPriorities} priorities completed
                </p>
              </div>

              {/* Meter 2: GitHub Verified Count */}
              <div className="rounded-xl border border-border bg-muted p-3 space-y-1">
                <div className="flex items-center justify-between">
                  <span className="text-[10px] font-mono font-bold uppercase tracking-wider text-muted-foreground">
                    Evidence links
                  </span>
                  <Github className="h-3.5 w-3.5 text-primary" />
                </div>
                <p className="text-lg font-bold font-mono text-foreground">
                  {linkedEvidenceCount}
                </p>
                <p className="text-[10px] text-muted-foreground font-mono">Linked to completed priorities</p>
              </div>

              {/* Meter 4: Evidence Source Telemetry */}
              <div className="rounded-xl border border-border bg-muted p-3 space-y-1">
                <div className="flex items-center justify-between">
                  <span className="text-[10px] font-mono font-bold uppercase tracking-wider text-muted-foreground">
                    Data Foundation
                  </span>
                  <Layers className="h-3.5 w-3.5 text-purple-700" />
                </div>
                <p className="text-lg font-bold font-mono text-foreground">
                  {plan.evidence_source_count}
                </p>
                <p className="text-[10px] text-muted-foreground font-mono">
                  Distinct job {plan.evidence_source_count === 1 ? 'target' : 'targets'}
                </p>
              </div>
            </div>
          </StudioCard>
        )}
      </header>

      {/* Error Notice */}
      {error && (
        <div className="flex items-center gap-2 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-700">
          <AlertTriangle className="h-4 w-4 shrink-0 text-rose-700" />
          <span>{error}</span>
          <button
            type="button"
            onClick={() => setError('')}
            className="ml-auto font-mono text-xs text-rose-700 hover:text-rose-700"
          >
            Dismiss
          </button>
        </div>
      )}

      {/* Quick Workbench for URL parameter skill when not in top 3 priorities */}
      {highlightedSkill && !isHighlightedSkillInPriorities && (
        <QuickSkillWorkbench
          skill={highlightedSkill}
          onOpenBlueprint={(skill) => setActiveBlueprintSkill(skill)}
        />
      )}

      {/* Main Priorities List */}
      {plan.priorities.length > 0 ? (
        <div className="space-y-6">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-mono font-bold uppercase tracking-wider text-foreground flex items-center gap-2">
              <span className="h-2 w-2 rounded-full bg-primary" />
              Prioritized Skill Blueprints ({plan.priorities.length})
            </h2>
            <span className="text-xs text-muted-foreground font-mono">
              Ordered by market occurrence frequency
            </span>
          </div>

          <div className="space-y-5">
            {plan.priorities.map((priority, index) => {
              const isVerifying = verifyingId === priority.id;
              const isCompleting = completingId === priority.id;
              const draft = completionDrafts[priority.id] || {
                evidenceUrl: '',
                externalConfirmation: false,
              };
              const check = verificationResults[priority.id];
              const verifyResult = check?.url === draft.evidenceUrl.trim() ? check.result : null;
              const isAnchorMatch =
                highlightedSkill &&
                priority.skill.toLowerCase() === highlightedSkill.toLowerCase();

              return (
                <div
                  key={priority.id || priority.skill}
                  id={`skill-${encodeURIComponent(priority.skill.toLowerCase())}`}
                  ref={(el) => {
                    priorityRefs.current[priority.id] = el;
                  }}
                  className={cn(
                    'transition-all duration-300 rounded-2xl',
                    isAnchorMatch && 'ring-2 ring-cyan-400 '
                  )}
                >
                  <StudioCard
                    variant="default"
                    className="p-6 border-border bg-card space-y-6"
                  >
                    {/* Priority Header */}
                    <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-4 border-b border-border pb-5">
                      <div className="space-y-1.5">
                        <div className="flex items-center gap-2">
                          <StudioBadge
                            variant={priority.status === 'completed' ? 'emerald' : 'cyan'}
                            size="xs"
                          >
                            Priority {index + 1}
                          </StudioBadge>
                          <span className="font-mono text-xs text-muted-foreground">
                            Gap in {priority.job_count} target {priority.job_count === 1 ? 'job' : 'jobs'}
                          </span>
                          {isAnchorMatch && (
                            <span className="rounded-full bg-accent border border-blue-200 px-2 py-0.5 text-[10px] font-mono font-bold text-primary">
                              Focused Anchor
                            </span>
                          )}
                        </div>
                        <h3 className="text-2xl font-bold text-foreground">{priority.skill}</h3>
                      </div>

                      {priority.blueprint_available ? (
                        <StudioButton
                          variant="secondary"
                          size="sm"
                          icon={Code2}
                          onClick={() => setActiveBlueprintSkill(priority.skill)}
                        >
                          View blueprint
                        </StudioButton>
                      ) : <p className="text-xs text-muted-foreground">No curated blueprint for this skill</p>}
                    </div>

                    {/* Next Action & Completion Rule */}
                    <div className="grid gap-4 sm:grid-cols-2">
                      <div className="rounded-xl border border-border bg-muted p-4 space-y-1.5">
                        <p className="text-[10px] font-mono font-bold uppercase tracking-wider text-primary">
                          Prescribed Next Action
                        </p>
                        <p className="text-xs leading-relaxed text-foreground">
                          {priority.next_action}
                        </p>
                      </div>

                      <div className="rounded-xl border border-border bg-muted p-4 space-y-1.5">
                        <p className="text-[10px] font-mono font-bold uppercase tracking-wider text-emerald-700 flex items-center gap-1.5">
                          <CheckCircle2 className="h-3.5 w-3.5 text-emerald-700" />
                          Verification Standard
                        </p>
                        <p className="text-xs leading-relaxed text-foreground">
                          {priority.completion_rule}
                        </p>
                      </div>
                    </div>

                    {/* Verification Deck: Completed vs Actionable Form */}
                    {priority.status === 'completed' ? (
                      <div className="rounded-xl border border-emerald-200 bg-emerald-50 p-4 space-y-2">
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <span className="text-xs font-mono font-bold text-emerald-700 flex items-center gap-2">
                            <ShieldCheck className="h-4 w-4 text-emerald-700" />
                            Completed with{' '}
                            {priority.evidence_url ? 'an evidence link' : 'your confirmation'}
                          </span>
                        </div>

                        {/^https?:\/\//i.test(priority.evidence_url || '') && (
                          <div className="flex items-center gap-2 pt-1">
                            <span className="text-xs font-mono text-muted-foreground">Proof Link:</span>
                            <a
                              href={priority.evidence_url}
                              target="_blank"
                              rel="noreferrer"
                              className="inline-flex items-center gap-1 text-xs font-mono text-primary hover:text-primary hover:underline truncate"
                            >
                              <span>{priority.evidence_url}</span>
                              <ExternalLink className="h-3 w-3 shrink-0" />
                            </a>
                          </div>
                        )}
                      </div>
                    ) : (
                      /* Active Evidence Submission & Inspection Deck */
                      <div className="space-y-4 rounded-xl border border-border bg-muted p-4.5">
                        <div className="space-y-2">
                          <label
                            htmlFor={`repo-url-${priority.id}`}
                            className="block text-xs font-mono font-bold text-foreground"
                          >
                            Evidence link
                          </label>
                          <div className="flex flex-col sm:flex-row gap-2">
                            <div className="relative flex-1">
                              <input
                                id={`repo-url-${priority.id}`}
                                type="url"
                                value={draft.evidenceUrl}
                                onChange={(e) =>
                                  updateCompletionDraft(priority.id, 'evidenceUrl', e.target.value)
                                }
                                placeholder="https://github.com/username/project-repo"
                                className="w-full rounded-xl border border-border bg-muted px-3.5 py-2.5 font-mono text-xs text-foreground placeholder:text-muted-foreground outline-none focus:border-primary focus:ring-1 focus:ring-cyan-500 transition"
                              />
                            </div>
                            {priority.blueprint_available ? <StudioButton
                              variant="secondary"
                              size="sm"
                              icon={Github}
                              loading={isVerifying}
                              disabled={Boolean(verifyingId) || !draft.evidenceUrl.trim()}
                              onClick={() => handleVerifyRepo(priority)}
                              className="shrink-0"
                            >
                              Check GitHub files
                            </StudioButton> : null}
                          </div>
                          {priority.blueprint_available ? <p className="text-[11px] text-muted-foreground">
                            For public GitHub projects, compare root file and folder names with the project checklist.
                          </p> : null}
                        </div>

                        {(isVerifying || verifyResult) && (
                          <RepositoryCheck loading={isVerifying} result={verifyResult} />
                        )}

                        {/* External Confirmation Checkbox */}
                        <label className="flex items-start gap-2.5 text-xs text-foreground cursor-pointer select-none">
                          <input
                            type="checkbox"
                            checked={draft.externalConfirmation}
                            onChange={(e) =>
                              updateCompletionDraft(
                                priority.id,
                                'externalConfirmation',
                                e.target.checked
                              )
                            }
                            className="mt-0.5 rounded border-border bg-muted text-primary focus:ring-cyan-500/40"
                          />
                          <span className="leading-snug">
                            I finished this work elsewhere.
                          </span>
                        </label>

                        {/* Mark Complete Action Button */}
                        <div className="flex justify-end pt-1">
                          <StudioButton
                            variant="primary"
                            size="sm"
                            loading={isCompleting}
                            disabled={isCompleting || (!draft.evidenceUrl.trim() && !draft.externalConfirmation)}
                            onClick={() => finishPriority(priority)}
                            icon={Check}
                          >
                            Mark complete
                          </StudioButton>
                        </div>
                      </div>
                    )}
                  </StudioCard>
                </div>
              );
            })}
          </div>
        </div>
      ) : (
        /* Empty State */
        <StudioCard
          variant="default"
          className="p-12 text-center border-dashed border-border bg-card space-y-4"
        >
          <div className="mx-auto grid h-14 w-14 place-items-center rounded-2xl bg-accent text-primary border border-blue-200">
            <BookOpenCheck className="h-7 w-7" />
          </div>
          <div className="space-y-2">
            <h3 className="text-xl font-bold text-foreground">
              No growth priorities yet
            </h3>
            <p className="mx-auto max-w-md text-xs leading-relaxed text-muted-foreground">
              Analyze job descriptions in Resume Studio, then refresh your plan to see recurring skill gaps.
            </p>
          </div>
          <div className="pt-2 flex flex-wrap justify-center gap-3">
            <Link to="/profile/tailor">
              <StudioButton variant="primary" size="md" icon={Sparkles}>
                Open Resume Studio
              </StudioButton>
            </Link>
            <Link to="/jobs">
              <StudioButton variant="secondary" size="md" icon={ArrowRight}>
                Explore Live Tech Roles
              </StudioButton>
            </Link>
          </div>
        </StudioCard>
      )}
    </div>
  );
};

export default Growth;
