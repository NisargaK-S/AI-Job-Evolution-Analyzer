"use client";

import { useEffect, useRef } from "react";

export type TaskDetailCategory =
  | "Highly Automatable"
  | "AI-augmented"
  | "Human-dependent";

// Local shape for this component only (not the backend response)
export interface TaskDetail {
  id: string;
  name: string;
  explanation?: string | null;
  importance: number | null;
  score: number;
  category: TaskDetailCategory;
  ratings?: {
    technical: number;
    manual: number;
    judgment: number;
  } | null;
  source?: string | null;
  evidence?: string | null;
}

type TaskDetailDrawerProps = {
  isOpen: boolean;
  onClose: () => void;
  task: TaskDetail | null;
};

// Color plus an icon and the text label, so meaning never relies on color alone
const CATEGORY_STYLES: Record<
  TaskDetailCategory,
  { badge: string; icon: string }
> = {
  "Highly Automatable": {
    badge: "border-red-200 bg-red-50 text-red-800",
    icon: "▲",
  },
  "AI-augmented": {
    badge: "border-amber-200 bg-amber-50 text-amber-900",
    icon: "◆",
  },
  "Human-dependent": {
    badge: "border-green-200 bg-green-50 text-green-800",
    icon: "●",
  },
};

const FOCUSABLE_SELECTOR =
  'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])';

export function TaskDetailDrawer({
  isOpen,
  onClose,
  task,
}: TaskDetailDrawerProps) {
  const panelRef = useRef<HTMLDivElement>(null);
  const closeButtonRef = useRef<HTMLButtonElement>(null);
  const onCloseRef = useRef(onClose);

  useEffect(() => {
    onCloseRef.current = onClose;
  }, [onClose]);

  const isVisible = isOpen && task !== null;

  // Focus handling, Escape to close, focus trap and page scroll lock
  useEffect(() => {
    if (!isVisible) return;

    const previouslyFocused = document.activeElement as HTMLElement | null;
    const previousOverflow = document.body.style.overflow;

    document.body.style.overflow = "hidden";
    closeButtonRef.current?.focus();

    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        onCloseRef.current();
        return;
      }

      if (event.key !== "Tab" || !panelRef.current) return;

      const focusable =
        panelRef.current.querySelectorAll<HTMLElement>(FOCUSABLE_SELECTOR);
      if (focusable.length === 0) return;

      const first = focusable[0];
      const last = focusable[focusable.length - 1];

      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first.focus();
      }
    };

    document.addEventListener("keydown", handleKeyDown);

    return () => {
      document.removeEventListener("keydown", handleKeyDown);
      document.body.style.overflow = previousOverflow;
      previouslyFocused?.focus();
    };
  }, [isVisible]);

  if (!isVisible || !task) return null;

  const categoryStyle = CATEGORY_STYLES[task.category];
  const explanation = task.explanation?.trim();
  const source = task.source?.trim();
  const evidence = task.evidence?.trim();

  const ratings = task.ratings
    ? [
        { label: "Technical (T)", value: task.ratings.technical },
        { label: "Manual (M)", value: task.ratings.manual },
        { label: "Judgment (J)", value: task.ratings.judgment },
      ]
    : null;

  return (
    <div className="fixed inset-0 z-50 flex justify-end">
      {/* Backdrop */}
      <div
        aria-hidden="true"
        onClick={onClose}
        className="absolute inset-0 bg-slate-900/50"
      />

      {/* Panel: full width on mobile, fixed width on larger screens */}
      <div
        ref={panelRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby="task-drawer-title"
        className="relative flex h-full w-full flex-col bg-white text-slate-900 shadow-2xl sm:max-w-md md:max-w-lg"
      >
        {/* Header */}
        <div className="flex items-start justify-between gap-4 border-b border-slate-200 px-5 py-4 md:px-6">
          <div className="min-w-0">
            <p className="text-xs font-semibold uppercase tracking-wide text-blue-600">
              Task details
            </p>
            <h2
              id="task-drawer-title"
              className="mt-1 break-words text-lg font-bold leading-snug"
            >
              {task.name}
            </h2>
          </div>

          <button
            ref={closeButtonRef}
            type="button"
            onClick={onClose}
            aria-label="Close task details"
            className="shrink-0 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-lg font-bold leading-none text-slate-700 transition hover:bg-slate-50 focus:outline-none focus-visible:ring-2 focus-visible:ring-blue-500 focus-visible:ring-offset-2"
          >
            ×
          </button>
        </div>

        {/* Scrollable content */}
        <div className="flex-1 space-y-6 overflow-y-auto px-5 py-5 md:px-6">
          {/* Category */}
          <div>
            <h3 className="text-sm font-semibold text-slate-700">Category</h3>
            <span
              className={`mt-2 inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-semibold ${categoryStyle.badge}`}
            >
              <span aria-hidden="true">{categoryStyle.icon}</span>
              {task.category}
            </span>
          </div>

          {/* Scores */}
          <dl className="grid grid-cols-2 gap-3">
            <div className="rounded-xl border border-slate-200 bg-slate-50 p-4">
              <dt className="text-xs font-semibold text-slate-600">
                AI exposure score
              </dt>
              <dd className="mt-1 text-2xl font-bold text-slate-900">
                {task.score}
              </dd>
            </div>
            <div className="rounded-xl border border-slate-200 bg-slate-50 p-4">
              <dt className="text-xs font-semibold text-slate-600">
                Importance
              </dt>
              <dd className="mt-1 text-2xl font-bold text-slate-900">
                {task.importance === null ? (
                  <span className="text-base font-medium text-slate-600">
                    Not available
                  </span>
                ) : (
                  task.importance
                )}
              </dd>
            </div>
          </dl>

          {/* Explanation */}
          <div>
            <h3 className="text-sm font-semibold text-slate-700">
              Why this score?
            </h3>
            <p className="mt-2 break-words text-sm leading-7 text-slate-700">
              {explanation || "No explanation is available for this task."}
            </p>
          </div>

          {/* T / M / J ratings */}
          <div>
            <h3 className="text-sm font-semibold text-slate-700">
              Technical, manual and judgment ratings
            </h3>
            {ratings ? (
              <dl className="mt-2 grid grid-cols-3 gap-3">
                {ratings.map((rating) => (
                  <div
                    key={rating.label}
                    className="rounded-xl border border-slate-200 bg-white p-3 text-center"
                  >
                    <dt className="text-xs font-semibold text-slate-600">
                      {rating.label}
                    </dt>
                    <dd className="mt-1 text-lg font-bold text-blue-700">
                      {rating.value}
                    </dd>
                  </div>
                ))}
              </dl>
            ) : (
              <p className="mt-2 text-sm text-slate-600">
                Ratings are not available for this task.
              </p>
            )}
          </div>

          {/* Source and evidence */}
          <div>
            <h3 className="text-sm font-semibold text-slate-700">
              Source and evidence
            </h3>
            {source || evidence ? (
              <div className="mt-2 space-y-2 text-sm leading-7 text-slate-700">
                {source && (
                  <p className="break-words">
                    <span className="font-semibold">Source:</span> {source}
                  </p>
                )}
                {evidence && <p className="break-words">{evidence}</p>}
              </div>
            ) : (
              <p className="mt-2 text-sm text-slate-600">
                No source or evidence is available for this task.
              </p>
            )}
          </div>
        </div>

        {/* Footer */}
        <div className="border-t border-slate-200 px-5 py-4 md:px-6">
          <button
            type="button"
            onClick={onClose}
            className="w-full rounded-lg bg-blue-600 py-3 text-sm font-semibold text-white transition hover:bg-blue-700 focus:outline-none focus-visible:ring-2 focus-visible:ring-blue-500 focus-visible:ring-offset-2"
          >
            Close
          </button>
        </div>
      </div>
    </div>
  );
}