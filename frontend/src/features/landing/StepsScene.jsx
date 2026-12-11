import { useState } from 'react';
import { AnimatePresence, m, useMotionValueEvent, useReducedMotion } from 'framer-motion';
import { Badge, Card, DiffView, List, ListRow } from '../../components/ui/index.js';
import { ProgressRing, ScrollScene } from '../../motion/index.js';
import { distance, duration, ease } from '../../motion/tokens.js';
import { Board } from '../applications/Board.jsx';
import { exampleWorkspace } from './exampleWorkspace.js';

const Preview = m.figure;
const steps = [
  { title: 'Find a role', copy: 'Read the requirements and see where your experience fits.' },
  { title: 'Tailor your resume', copy: 'Check suggested changes against the work you have actually done.' },
  { title: 'Track every application', copy: 'Keep the current stage and next action together.' },
];

function StepContent({ index }) {
  if (index === 0) return (
    <Card className="grid gap-4">
      <h3 className="text-title-3">Backend Intern</h3>
      <div className="flex items-center gap-4">
        <ProgressRing value={50} label="Example requirements matched" tone="accent" />
        <div><p className="text-callout font-medium">Evidence found</p><p className="text-footnote text-fg-secondary">Built a Python API for a campus library.</p></div>
      </div>
      <List><ListRow title="Docker" meta="Missing from the example resume" trailing={<Badge tone="warning">Gap</Badge>} /></List>
    </Card>
  );
  if (index === 1) return (
    <Card className="grid gap-4">
      <h3 className="text-title-3">Review a change</h3>
      <DiffView before="Built an API for the library." after="Built and tested a Python API for the campus library." />
      <p className="text-footnote text-fg-secondary">Source: the student's original project description.</p>
    </Card>
  );
  return <Board applications={exampleWorkspace} displayOnly />;
}

function AnimatedSteps({ progress }) {
  const [active, setActive] = useState(() => progress.get() >= 0.66 ? 2 : progress.get() >= 0.33 ? 1 : 0);
  useMotionValueEvent(progress, 'change', (value) => setActive(value >= 0.66 ? 2 : value >= 0.33 ? 1 : 0));

  return (
    <div className="mx-auto grid min-h-dvh max-w-page items-center gap-6 px-4 py-12 md:grid-cols-[2fr_minmax(0,3fr)] lg:px-8">
      <div className="grid gap-4">
        {steps.map((item, index) => (
          <div key={item.title} className={`border-l-2 pl-4 ${active === index ? 'border-ink text-fg' : 'border-line text-fg-tertiary'}`}>
            <h3 className="text-title-2">{item.title}</h3>
            {active === index && <p className="mt-2 text-body text-fg-secondary">{item.copy}</p>}
          </div>
        ))}
      </div>
      <div className="min-w-0">
        <AnimatePresence initial={false} mode="popLayout">
          <Preview key={active} initial={{ opacity: 0, y: distance.xs }} animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0 }} transition={{ duration: duration.base, ease: ease.out }}>
            <StepContent index={active} />
            <figcaption className="mt-3 text-footnote text-fg-tertiary">Example workspace</figcaption>
          </Preview>
        </AnimatePresence>
      </div>
    </div>
  );
}

export function StepsScene() {
  const reduced = useReducedMotion();
  if (reduced) {
    return (
      <div className="mx-auto grid max-w-page gap-12 px-4 py-16 sm:px-6 lg:px-8">
        {steps.map((step, index) => (
          <section className="grid gap-3" key={step.title}>
            <h3 className="text-title-2">{step.title}</h3>
            <p className="text-body text-fg-secondary">{step.copy}</p>
            <figure className="min-w-0"><StepContent index={index} /><figcaption className="mt-3 text-footnote text-fg-tertiary">Example workspace</figcaption></figure>
          </section>
        ))}
      </div>
    );
  }
  return <ScrollScene>{(progress) => <AnimatedSteps progress={progress} />}</ScrollScene>;
}
