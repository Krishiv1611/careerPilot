import { Badge } from './Badge.jsx';

export function ProvenanceBadge({ provenance }) {
  if (provenance?.startsWith('llm:')) return <Badge>Drafted by AI</Badge>;
  if (provenance === 'template') return <Badge>Template</Badge>;
  if (provenance?.startsWith('rule:')) return <Badge>Rule-based</Badge>;
  return null;
}
