import { NavLink } from 'react-router-dom';
import { BriefcaseBusiness, ChartNoAxesColumnIncreasing, FileText, House, Search } from 'lucide-react';
import { primaryNavigation } from '../../app/navigation';

const icons = { today: House, jobs: Search, profile: FileText, applications: BriefcaseBusiness, growth: ChartNoAxesColumnIncreasing };
const labels = { jobs: 'Jobs', profile: 'Resume' };

export default function MobileNavigation() {
  return (
    <nav className="workspace-mobile-nav" aria-label="Primary navigation">
      {primaryNavigation.map(({ id, label, path }) => {
        const Icon = icons[id];
        return (
          <NavLink key={id} to={path} aria-label={label}>
            <Icon size={20} aria-hidden="true" />
            {labels[id] || label}
          </NavLink>
        );
      })}
    </nav>
  );
}
