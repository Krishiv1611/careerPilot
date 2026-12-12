import { X } from 'lucide-react';
import { Icon } from '../../components/ui/index.js';

export function SkillChips({ skills, onRemove }) {
  return (
    <ul className="flex flex-wrap gap-2">
      {skills.map((skill) => (
        <li key={skill}>
          <button type="button" aria-label={`Remove ${skill}`} onClick={() => onRemove(skill)}
            className="inline-flex items-center gap-1 rounded-sm border border-line bg-surface-sunken px-2 py-0.5 text-caption text-fg-secondary hover:border-line-strong">
            {skill}<Icon as={X} />
          </button>
        </li>
      ))}
    </ul>
  );
}
