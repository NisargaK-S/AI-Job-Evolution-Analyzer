
type DisclaimerProps = {
  children?: string;
  className?: string;
};

export function Disclaimer({
  children = "Results are AI exposure estimates based on task analysis. They are not predictions of job loss or of any individual’s career outcome.",
  className = "",
}: DisclaimerProps) {
  return (
    <aside
      role="note"
      className={`rounded-xl border border-slate-200 bg-slate-50 p-4 text-sm leading-6 text-slate-600 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300 ${className}`}
    >
      <strong className="font-semibold text-slate-800 dark:text-slate-100">
        Disclaimer:
      </strong>{" "}
      {children}
    </aside>
  );
}
