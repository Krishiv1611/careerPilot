import { NavLink } from 'react-router-dom';
import { ChartNoAxesColumnIncreasing, BriefcaseBusiness, FileText, House, LogOut, Search, Settings } from 'lucide-react';
import { primaryNavigation } from '../../app/navigation';
import { useAuth } from '../../context/auth-context';
import Brand from './Brand';

const navigationIcons = {
  today: House,
  jobs: Search,
  profile: FileText,
  applications: BriefcaseBusiness,
  growth: ChartNoAxesColumnIncreasing,
};

export default function AppSidebar() {
  const { user, logout } = useAuth();
  const name = user?.full_name || user?.name || user?.email;
  return (
    <aside className="workspace-sidebar">
      <Brand to="/dashboard" />
      <nav className="workspace-links" aria-label="Primary navigation">
        {primaryNavigation.map(({ id, label, path }) => {
          const Icon = navigationIcons[id];
          return (
            <NavLink key={id} to={path} className="workspace-link">
              <Icon size={19} aria-hidden="true" />
              {label}
            </NavLink>
          );
        })}
      </nav>
      <div className="workspace-account">
        <NavLink to="/settings" className="workspace-link"><Settings size={19} aria-hidden="true" /> Settings</NavLink>
        <div className="workspace-user">
          <span className="workspace-avatar" aria-hidden="true">{name?.slice(0, 1).toUpperCase()}</span>
          <span className="min-w-0 flex-1 truncate text-sm font-medium" title={name}>{name}</span>
          <button type="button" onClick={logout} className="workspace-icon-button" aria-label="Sign out" title="Sign out"><LogOut size={16} /></button>
        </div>
      </div>
    </aside>
  );
}
