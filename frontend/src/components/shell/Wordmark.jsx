import { Link } from 'react-router-dom';

export function Wordmark({ to = '/' }) {
  return (
    <Link to={to} className="inline-flex w-fit items-center gap-2 text-body-lg font-semibold tracking-tight text-fg">
      <svg aria-hidden="true" width="20" height="20" viewBox="0 0 32 32" fill="currentColor">
        <path d="M27.09 11.41A12 12 0 1 0 27.09 20.59L17.8 16Z" />
      </svg>
      CareerPilot
    </Link>
  );
}
