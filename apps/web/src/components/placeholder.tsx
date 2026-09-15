export function Placeholder({
  title,
  description,
  next,
}: {
  title: string;
  description: string;
  next: string;
}) {
  return (
    <section>
      <p className="mb-3 text-xs font-semibold uppercase tracking-widest text-sky-800">
        Foundation · Milestone 1
      </p>
      <h1 className="text-3xl font-semibold tracking-tight">{title}</h1>
      <p className="mt-3 max-w-2xl leading-7 text-slate-600">{description}</p>
      <div className="mt-8 rounded-lg border border-dashed border-slate-300 bg-white p-8">
        <h2 className="font-semibold">Planned for a later milestone</h2>
        <p className="mt-2 max-w-2xl leading-7 text-slate-600">{next}</p>
      </div>
    </section>
  );
}
