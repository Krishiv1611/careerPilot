import { m, useReducedMotion } from 'framer-motion';
import { BriefcaseBusiness, ChartNoAxesColumnIncreasing, FileText, House, LogOut, Search, Settings } from 'lucide-react';
import { NavLink } from 'react-router-dom';
import { primaryNavigation } from '../../app/navigation.js';
import { useAuth } from '../../context/auth-context.js';
import { cn } from '../../lib/utils.js';
import { spring } from '../../motion/tokens.js';
import { Avatar, Icon, IconButton } from '../ui/index.js';
import { Wordmark } from './Wordmark.jsx';

const icons = {
  today: House, jobs: Search, applications: BriefcaseBusiness, profile: FileText,
  growth: ChartNoAxesColumnIncreasing, settings: Settings,
};
const Indicator = m.span;

export function WorkspaceIcon({ id, size }) {
  return <Icon as={icons[id]} size={size} />;
}

export function Sidebar() {
  const { user, logout } = useAuth();
  const reduced = useReducedMotion();
  const label = user?.full_name || user?.email || 'Account';

  return (
    <aside className="sticky top-0 hidden h-dvh w-60 shrink-0 flex-col border-r border-line bg-surface px-4 py-6 md:flex">
      <div className="px-3"><Wordmark to="/dashboard" /></div>
      <nav aria-label="Workspace" className="mt-8 grid gap-1">
        {primaryNavigation.map(({ id, label: name, path }) => (
          <NavLink
            to={path}
            key={id}
            className={({ isActive }) => cn(
              'relative flex min-h-9 items-center gap-3 rounded-md px-3 text-callout font-medium transition-colors hover:bg-surface-sunken',
              isActive ? 'text-fg' : 'text-fg-secondary',
            )}
          >
            {({ isActive }) => (
              <>
                {isActive && (
                  <Indicator
                    aria-hidden="true"
                    layoutId={reduced ? undefined : 'nav-indicator'}
                    transition={spring.snappy}
                    className="absolute inset-y-2 left-0 w-0.5 rounded-full bg-ink"
                  />
                )}
                <WorkspaceIcon id={id} size="md" />
                {name}
              </>
            )}
          </NavLink>
        ))}
      </nav>
      <div className="mt-auto flex items-center gap-2 border-t border-line pt-4">
        <Avatar name={label} />
        <div className="min-w-0 flex-1">
          <p className="truncate text-callout font-medium text-fg">{label}</p>
          {user?.full_name && <p className="truncate text-caption text-fg-tertiary">{user.email}</p>}
        </div>
        <IconButton label="Sign out" icon={LogOut} onClick={logout} />
      </div>
    </aside>
  );
}
