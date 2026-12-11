import { Link } from 'react-router-dom';
import { Button, Card } from '../../components/ui/index.js';

export function NextStep({ action }) {
  if (!action) return null;
  return (
    <Card as="section" padding="lg" className="flex flex-wrap items-center justify-between gap-4">
      <div className="min-w-0">
        <p className="mb-1 text-caption text-fg-tertiary">Next step</p>
        <h2 className="text-title-3">{action.title}</h2>
        <p className="mt-1 max-w-prose text-body text-fg-secondary">{action.description}</p>
      </div>
      <Button asChild><Link to={action.path}>{action.action}</Link></Button>
    </Card>
  );
}
