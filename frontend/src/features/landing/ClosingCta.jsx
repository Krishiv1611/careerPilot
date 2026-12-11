import { Link } from 'react-router-dom';
import { Button } from '../../components/ui/Button.jsx';

export function ClosingCta({ signedIn }) {
  return (
    <section className="grid justify-items-center gap-4 border-y border-line bg-surface px-4 py-16 text-center lg:py-24">
      <h2 className="text-display text-fg">Prepare for the next role.</h2>
      <Button asChild size="lg"><Link to={signedIn ? '/dashboard' : '/signup'}>{signedIn ? 'Open workspace' : 'Create workspace'}</Link></Button>
    </section>
  );
}
