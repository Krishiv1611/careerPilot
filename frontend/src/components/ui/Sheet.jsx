import { Dialog as Primitive } from 'radix-ui';
import { narrowScreen, useMediaQuery } from '../../lib/useMediaQuery.js';
import { Overlay } from './Overlay.jsx';

export function Sheet({ side = 'right', ...props }) {
  const narrow = useMediaQuery(narrowScreen);
  return <Overlay primitive={Primitive} {...props} side={narrow ? 'bottom' : side} />;
}
