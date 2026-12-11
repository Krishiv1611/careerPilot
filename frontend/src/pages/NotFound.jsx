import { Link } from 'react-router-dom';
import { Button } from '../components/ui/Button.jsx';
import { PageHeader } from '../components/ui/PageHeader.jsx';

export default function NotFound() {
  return (
    <section className="mx-auto grid max-w-prose justify-items-start gap-5 px-4 py-16">
      <PageHeader title="Page not found" description="The page you opened might have moved." />
      <Button asChild><Link to="/dashboard">Back to Today</Link></Button>
    </section>
  );
}
