export const duration = { instant: 0.1, fast: 0.16, base: 0.24, slow: 0.36, slower: 0.56 };
export const ease = {
  standard: [0.2, 0, 0, 1],
  out: [0.16, 1, 0.3, 1],
  in: [0.4, 0, 1, 1],
  inOut: [0.65, 0, 0.35, 1],
};
export const spring = {
  snappy: { type: 'spring', stiffness: 500, damping: 40, mass: 1 },
  smooth: { type: 'spring', stiffness: 300, damping: 34, mass: 1 },
  gentle: { type: 'spring', stiffness: 170, damping: 26, mass: 1 },
  press: { type: 'spring', stiffness: 700, damping: 45, mass: 1 },
  scroll: { stiffness: 120, damping: 30, restDelta: 0.001 },
};
export const distance = { xs: 4, sm: 8, md: 12, lg: 16 };
export const stagger = { list: 0.035, grid: 0.05, max: 0.3 };
