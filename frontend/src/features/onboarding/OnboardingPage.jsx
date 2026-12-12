import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { apiErrorMessage } from '../../app/api-errors.js';
import { Button, InlineNotice } from '../../components/ui/index.js';
import { Wordmark } from '../../components/shell/Wordmark.jsx';
import { useAuth } from '../../context/auth-context.js';
import { markOnboarded, saveOnboardingStep } from '../../services/api.js';
import { EvidenceStep } from './EvidenceStep.jsx';
import { FirstApplicationStep } from './FirstApplicationStep.jsx';
import { FirstMatchesStep } from './FirstMatchesStep.jsx';
import { TargetsStep } from './TargetsStep.jsx';

const STEPS = [
  { label: 'Evidence', title: 'Start with your evidence' },
  { label: 'Targets', title: 'What are you looking for?' },
  { label: 'Matches', title: 'Your first matches' },
  { label: 'Apply', title: 'Your first application' },
];

export function OnboardingPage() {
  const { user, refreshSession } = useAuth();
  const navigate = useNavigate();
  const [step, setStep] = useState(() => Math.min(Math.max(user?.onboarding_step ?? 0, 0), STEPS.length - 1));
  const [skills, setSkills] = useState([]);
  const [job, setJob] = useState(null);
  const [error, setError] = useState('');
  const [leaving, setLeaving] = useState(false);

  function go(next) {
    setStep(next);
    // Progress is a convenience for resuming later; a failed save must not block the wizard.
    saveOnboardingStep(next).catch(() => {});
  }

  async function finish() {
    setLeaving(true);
    setError('');
    try {
      await markOnboarded();
      await refreshSession();
      navigate('/dashboard', { replace: true });
    } catch (cause) {
      setError(apiErrorMessage(cause, 'Could not finish setup. Try again.'));
      setLeaving(false);
    }
  }

  return (
    <div className="min-h-dvh bg-canvas text-fg">
      <header className="mx-auto flex max-w-reading items-center justify-between gap-4 px-6 py-5">
        <Wordmark />
        <Button variant="ghost" size="sm" onClick={finish} loading={leaving}>Skip setup</Button>
      </header>
      <main id="main" tabIndex={-1} className="mx-auto grid max-w-reading gap-8 px-6 pb-16">
        <ol className="flex flex-wrap gap-x-6 gap-y-2 text-caption" aria-label="Setup progress">
          {STEPS.map(({ label }, index) => (
            <li key={label} aria-current={index === step ? 'step' : undefined}
              className={index === step ? 'font-medium text-fg' : index < step ? 'text-fg-secondary' : 'text-fg-tertiary'}>
              {index + 1}. {label}
            </li>
          ))}
        </ol>
        <h1 className="text-title-1">{STEPS[step].title}</h1>
        {error && <InlineNotice tone="danger">{error}</InlineNotice>}
        {step === 0 && <EvidenceStep skills={skills} onSkills={setSkills} onContinue={() => go(1)} />}
        {step === 1 && <TargetsStep skills={skills} onSaved={() => go(2)} />}
        {step === 2 && <FirstMatchesStep onPick={(picked) => { setJob(picked); go(3); }} />}
        {step === 3 && <FirstApplicationStep job={job} onBack={() => go(2)} onFinish={finish} />}
        {step > 0 && step < 3 && (
          <div className="flex flex-wrap gap-3 border-t border-line pt-4">
            <Button variant="ghost" size="sm" onClick={() => go(step - 1)}>Back</Button>
            <Button variant="ghost" size="sm" onClick={() => go(step + 1)}>Skip this step</Button>
          </div>
        )}
      </main>
    </div>
  );
}
