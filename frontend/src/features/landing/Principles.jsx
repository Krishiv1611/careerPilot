const principles = [
  ['Your resume stays yours', 'Keep your original file and choose which edits go into a new version.'],
  ['Every suggestion shows its evidence', 'Review the resume excerpts and job requirements behind a proposed change.'],
  ['Nothing is sent without you', 'Outreach stays a draft until you copy it into the channel you choose.'],
];

export function Principles() {
  return (
    <section id="privacy" aria-label="How CareerPilot handles your work" className="mx-auto grid max-w-page gap-6 px-4 py-16 md:grid-cols-3 md:px-6 lg:px-8 lg:py-24">
      {principles.map(([title, copy]) => (
        <div key={title} className="border-t border-line pt-4">
          <h2 className="text-title-3">{title}</h2>
          <p className="mt-2 text-body text-fg-secondary">{copy}</p>
        </div>
      ))}
    </section>
  );
}
