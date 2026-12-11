const pixels = { sm: 16, md: 18, lg: 24 };

export function Icon({ as: Glyph, size = 'sm', ...props }) {
  return <Glyph aria-hidden="true" {...props} size={pixels[size]} strokeWidth={1.5} absoluteStrokeWidth />;
}
