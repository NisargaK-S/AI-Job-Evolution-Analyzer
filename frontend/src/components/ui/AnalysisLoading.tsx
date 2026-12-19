const PIPELINE_STEPS = [
  "Matching occupation",
  "Analyzing tasks",
  "Comparing skills",
] as const;

type AnalysisLoadingProps = {
  /**
   * Zero-based index of the step currently running (0, 1 or 2).
   * Steps before it show as completed, steps after it as pending.
   * Pass PIPELINE_STEPS.length (3) to show every step as completed.
   */
  currentStep: number;
};

export function AnalysisLoading({ currentStep }: AnalysisLoadingProps) {
  const total = PIPELINE_STEPS.length;
  const activeStep = Math.min(Math.max(Math.floor(currentStep), 0), total);
  const completedCount = activeStep;
  const percent = Math.round((completedCount / total) * 100);

  const currentLabel =
    activeStep < total
      ? `Step ${activeStep + 1} of ${total}: ${PIPELINE_STEPS[activeStep]}`
      : "All steps complete";

  return (
    <div
      role="status"
      aria-live="polite"
      className="mx-auto w-full max-w-xl rounded-2xl border border-slate-200 bg-white p-6 text-slate-900 shadow-lg md:p-10"
    >
      <div className="text-center">
        <div
          aria-hidden="true"
          className="mx-auto mb-5 h-12 w-12 animate-spin rounded-full border-4 border-blue-100 border-t-blue-600"
        />
        <h2 className="text-2xl font-bold tracking-tight">
          Analyzing Your Job
        </h2>
        <p className="mt-2 text-sm text-slate-600">{currentLabel}</p>
      </div>

      {/* Progress bar */}
      <div
        role="progressbar"
        aria-label="Analysis progress"
        aria-valuemin={0}
        aria-valuemax={total}
        aria-valuenow={completedCount}
        aria-valuetext={`${completedCount} of ${total} steps completed`}
        className="mt-6 h-2.5 w-full overflow-hidden rounded-full bg-slate-100"
      >
        <div
          className="h-full rounded-full bg-blue-600 transition-all duration-500"
          style={{ width: `${percent}%` }}
        />
      </div>

      {/* Steps */}
      <ol className="mt-8 space-y-3">
        {PIPELINE_STEPS.map((label, index) => {
          const isCompleted = index < activeStep;
          const isActive = index === activeStep;

          const rowStyle = isActive
            ? "border-blue-300 bg-blue-50 text-blue-900"
            : isCompleted
              ? "border-green-200 bg-green-50 text-green-900"
              : "border-slate-200 bg-white text-slate-500";

          const statusText = isCompleted
            ? "Completed"
            : isActive
              ? "In progress"
              : "Pending";

          return (
            <li
              key={label}
              aria-current={isActive ? "step" : undefined}
              className={`flex items-center gap-3 rounded-xl border px-4 py-3 transition ${rowStyle}`}
            >
              {/* Status icon */}
              <span
                aria-hidden="true"
                className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-full text-sm font-bold ${
                  isCompleted
                    ? "bg-green-600 text-white"
                    : isActive
                      ? "bg-blue-600 text-white"
                      : "bg-slate-100 text-slate-500"
                }`}
              >
                {isCompleted ? (
                  "✓"
                ) : isActive ? (
                  <span className="h-3 w-3 animate-pulse rounded-full bg-white" />
                ) : (
                  index + 1
                )}
              </span>

              <span
                className={`min-w-0 flex-1 text-sm md:text-base ${
                  isActive ? "font-semibold" : "font-medium"
                }`}
              >
                {label}
              </span>

              {/* Text status, so state never relies on color alone */}
              <span className="shrink-0 text-xs font-medium">{statusText}</span>
            </li>
          );
        })}
      </ol>

      <p className="mt-6 text-center text-sm text-slate-600">
        This may take a few moments. Please don&apos;t close this page.
      </p>
    </div>
  );
}