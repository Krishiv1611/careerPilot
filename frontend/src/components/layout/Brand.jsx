import { Navigation } from 'lucide-react';
import { Link } from 'react-router-dom';

export default function Brand({ to = '/' }) {
  return (
    <Link to={to} className="workspace-brand">
      <span className="workspace-mark"><Navigation size={19} fill="currentColor" aria-hidden="true" /></span>
      CareerPilot
    </Link>
  );
}
