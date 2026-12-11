import { useAuth } from '../../context/auth-context.js';
import { ClosingCta } from './ClosingCta.jsx';
import { Footer } from './Footer.jsx';
import { Hero } from './Hero.jsx';
import { Principles } from './Principles.jsx';
import { ProductFrame } from './ProductFrame.jsx';
import { StepsScene } from './StepsScene.jsx';

export function LandingPage() {
  const { user } = useAuth();
  return (
    <div className="bg-canvas text-fg">
      <Hero signedIn={Boolean(user)} />
      <ProductFrame />
      <StepsScene />
      <Principles />
      <ClosingCta signedIn={Boolean(user)} />
      <Footer />
    </div>
  );
}
