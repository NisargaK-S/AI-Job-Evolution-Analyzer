
"use client";

import { Cell, Pie, PieChart, ResponsiveContainer, Tooltip } from "recharts";

export type DonutCategory =
  | "Highly Automatable"
  | "AI-augmented"
  | "Human-dependent";

export type CategoryCounts = Record<DonutCategory, number>;

type CategoryDonutProps = {
  counts: CategoryCounts;
  title?: string;
};

const CATEGORIES: DonutCategory[] = [
  "Highly Automatable",
  "AI-augmented",
  "Human-dependent",
];

const CATEGORY_STYLES: Record<
  DonutCategory,
  { color: string; icon: string; badge: string }
> = {
  "Highly Automatable": {
    color: "#dc2626",
    icon: "▲",
    badge:
      "border-red-200 bg-red-50 text-red-800 dark:border-red-900 dark:bg-red-950 dark:text-red-300",
  },
  "AI-augmented": {
    color: "#f59e0b",
    icon: "◆",
    badge:
      "border-amber-200 bg-amber-50 text-amber-900 dark:border-amber-900 dark:bg-amber-950 dark:text-amber-300",
  },
  "Human-dependent": {
    color: "#16a34a",
    icon: "●",
    badge:
      "border-green-200 bg-green-50 text-green-800 dark:border-green-900 dark:bg-green-950 dark:text-green-300",
  },
};

function toCount(value: number): number {
  return Number.isFinite(value) && value > 0 ? Math.floor(value) : 0;
}

export function CategoryDonut({
  counts,
  title = "Task Category Distribution",
}: CategoryDonutProps) {
  const rows = CATEGORIES.map((category) => ({
    category,
    count: toCount(counts[category]),
  }));

  const total = rows.reduce((sum, row) => sum + row.count, 0);

  const rowsWithPercent = rows.map((row) => ({
    ...row,
    percent: total > 0 ? Math.round((row.count / total) * 100) : 0,
  }));

  const chartData = rowsWithPercent.filter((row) => row.count > 0);

  const summary = rowsWithPercent
    .map(
      (row) =>
        `${row.category}: ${row.count} ${row.count === 1 ? "task" : "tasks"} (${row.percent}%)`
    )
    .join(". ");

  return (
    <section
      aria-labelledby="category-donut-heading"
      className="rounded-2xl border border-slate-200 bg-white p-4 text-slate-900 shadow-sm dark:border-slate-800 dark:bg-slate-900 dark:text-slate-100 md:p-6"
    >
      <h2
        id="category-donut-heading"
        className="text-xl font-bold tracking-tight"
      >
        {title}
      </h2>

      {total === 0 ? (
        <div
          role="status"
          className="mt-4 rounded-xl border border-dashed border-slate-300 bg-slate-50 p-8 text-center dark:border-slate-700 dark:bg-slate-800"
        >
          <p className="font-semibold text-slate-800 dark:text-slate-200">
            No tasks to display
          </p>
          <p className="mt-1 text-sm text-slate-600 dark:text-slate-400">
            The category chart appears once task data is available.
          </p>
        </div>
      ) : (
        <div className="mt-4 grid items-center gap-6 md:grid-cols-2">
          <div
            role="img"
            aria-label={`${title}. ${summary}`}
            className="relative h-64 w-full"
          >
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={chartData}
                  dataKey="count"
                  nameKey="category"
                  innerRadius="60%"
                  outerRadius="90%"
                  paddingAngle={chartData.length > 1 ? 2 : 0}
                  stroke="none"
                  isAnimationActive={false}
                >
                  {chartData.map((row) => (
                    <Cell
                      key={row.category}
                      fill={CATEGORY_STYLES[row.category].color}
                    />
                  ))}
                </Pie>

                <Tooltip
                  contentStyle={{
                    backgroundColor: "#ffffff",
                    border: "1px solid #cbd5e1",
                    borderRadius: "8px",
                    color: "#0f172a",
                  }}
                  formatter={(value, name) => [
                    `${value} ${value === 1 ? "task" : "tasks"}`,
                    String(name),
                  ]}
                />
              </PieChart>
            </ResponsiveContainer>

            <div
              aria-hidden="true"
              className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center"
            >
              <span className="text-3xl font-bold text-slate-900 dark:text-slate-100">
                {total}
              </span>
              <span className="text-xs font-medium text-slate-600 dark:text-slate-400">
                {total === 1 ? "task" : "tasks"}
              </span>
            </div>
          </div>

          <ul className="space-y-3">
            {rowsWithPercent.map((row) => {
              const style = CATEGORY_STYLES[row.category];

              return (
                <li
                  key={row.category}
                  className={`flex items-center justify-between gap-3 rounded-xl border px-4 py-3 ${style.badge}`}
                >
                  <span className="flex min-w-0 items-center gap-2 text-sm font-semibold">
                    <span
                      aria-hidden="true"
                      className="h-3 w-3 shrink-0 rounded-full"
                      style={{ backgroundColor: style.color }}
                    />
                    <span aria-hidden="true">{style.icon}</span>
                    <span className="break-words">{row.category}</span>
                  </span>

                  <span className="shrink-0 text-right text-sm">
                    <span className="font-bold">{row.count}</span>{" "}
                    {row.count === 1 ? "task" : "tasks"}
                    <span className="ml-2 font-semibold">
                      ({row.percent}%)
                    </span>
                  </span>
                </li>
              );
            })}
          </ul>
        </div>
      )}
    </section>
  );
}
