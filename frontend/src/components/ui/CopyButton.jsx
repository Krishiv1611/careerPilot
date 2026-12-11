import { useState } from 'react';
import { Check, Copy } from 'lucide-react';
import { SwapIcon } from '../../motion/SwapIcon.jsx';
import { Button } from './Button.jsx';
import { Icon } from './Icon.jsx';

export function CopyButton({ value, label = 'Copy', children, ...props }) {
  const [state, setState] = useState(null);

  async function copy() {
    try {
      await navigator.clipboard.writeText(value);
      setState({ value, label: 'Copied' });
    } catch {
      setState({ value, label: 'Could not copy' });
    }
  }

  const active = state?.value === value ? state.label : null;
  return (
    <Button {...props} variant={props.variant ?? 'secondary'} onClick={copy}>
      <SwapIcon value={active} className="relative inline-flex">
        <Icon as={active === 'Copied' ? Check : Copy} />
      </SwapIcon>
      <span aria-live="polite">{active ?? children ?? label}</span>
    </Button>
  );
}
