import { Wordmark } from '../../components/shell/Wordmark.jsx';

export function Footer() {
  return (
    <footer className="mx-auto flex max-w-page flex-wrap items-center justify-between gap-4 px-4 py-8 sm:px-6 lg:px-8">
      <Wordmark />
      <nav aria-label="About CareerPilot" className="flex items-center gap-4 text-callout text-fg-secondary">
        <a href="#privacy" className="hover:text-fg">Privacy</a>
        <a href="https://github.com/Krishiv1611/careerPilot" target="_blank" rel="noreferrer" className="hover:text-fg">GitHub</a>
      </nav>
    </footer>
  );
}
