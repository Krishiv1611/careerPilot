import { Dialog as Primitive } from 'radix-ui';
import { Overlay } from './Overlay.jsx';

export function Dialog(props) {
  return <Overlay primitive={Primitive} {...props} />;
}
