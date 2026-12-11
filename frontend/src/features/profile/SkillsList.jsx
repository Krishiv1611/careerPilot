import { useState } from 'react';
import { Search } from 'lucide-react';
import { Badge, Field, Input } from '../../components/ui/index.js';

function title(group) {
  const text = group.replaceAll('_', ' ');
  return text.charAt(0).toUpperCase() + text.slice(1);
}

export function SkillsList({ resumes, profile }) {
  const [filter, setFilter] = useState('');
  const groups = new Map();
  const assigned = new Set();
  const query = filter.trim().toLowerCase();
  for (const resume of resumes) {
    for (const [group, skills] of Object.entries(resume.skill_categories ?? {})) {
      const current = groups.get(group) ?? new Set();
      for (const skill of skills) {
        if (assigned.has(skill.toLowerCase())) continue;
        current.add(skill);
        assigned.add(skill.toLowerCase());
      }
      groups.set(group, current);
    }
  }
  const other = (profile.skills ?? []).filter((skill) => !assigned.has(skill.toLowerCase()));
  if (other.length) groups.set('other', new Set(other));
  const matches = [...groups].map(([group, skills]) => [group, [...skills].filter((skill) => skill.toLowerCase().includes(query))])
    .filter(([, skills]) => skills.length);

  return (
    <div className="grid gap-4">
      {groups.size > 0 && <Field label="Search detected skills"><Input leadingIcon={Search} value={filter} onChange={(event) => setFilter(event.target.value)} /></Field>}
      {matches.length ? (
        <dl className="grid gap-4">
          {matches.map(([group, skills]) => (
            <div key={group} className="grid gap-2 border-b border-line pb-4">
              <dt className="text-callout font-medium">{title(group)}</dt>
              <dd className="flex flex-wrap gap-2">{skills.map((skill) => <Badge key={skill}>{skill}</Badge>)}</dd>
            </div>
          ))}
        </dl>
      ) : <p className="text-callout text-fg-secondary">{filter ? 'No detected skills match that search.' : 'Upload a resume to see the skills it contains.'}</p>}
    </div>
  );
}
