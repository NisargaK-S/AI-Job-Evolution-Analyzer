
"use client";

import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  LabelList,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

export type ScoreBarCategory =
  | "Highly Automatable"
  | "AI-augmented"
  | "Human-dependent";

export interface TaskScoreItem {
  id: string;
  name: string;
  score: number;
  category: ScoreBarCategory;
}

type TaskScoreBarsProps = {
  tasks: TaskScoreItem[];
  title?: string;
};

const CATEGORIES: ScoreBarCategory[] = [
  "Highly Automatable",
  "AI-augmented",
  "Human-dependent",
];

const CATEGORY_STYLES: Record<
  ScoreBarCategory,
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

const MAX_LABEL_LENGTH = 24;
const ROW_HEIGHT = 36;

function shortenName(name: string): string {
  return name.length > MAX_LABEL_LENGTH
    ? `${name.slice(0, MAX_LABEL_LENGTH - 1).trimEnd()}…`
    : name;
}

function TaskNameTick(props: {
  x?: number;
  y?: number;
  payload?: { value: string };
}) {
  const { x = 0, y = 0, payload } = props;
  const fullName = String(payload?.value ?? "");

  return (
    <text
      x={x - 6}
      y={y}
      textAnchor="end"
      dominantBaseline="middle"
      fontSize={12}
      fill="#94a3b8"
    >
      <title>{fullName}</title>
      {shortenName(fullName)}
    </text>
  );
}

function ScoreTooltip(props: {
  active?: boolean;
  payload?: { payload: TaskScoreItem }[];
}) {
  const { active, payload } = props;

  if (!active || !payload || payload.length === 0) return null;

  const task = payload[0].payload;
  const style = CATEGORY_STYLES[task.category];

  return (
    <div className="max-w-xs rounded-lg border border-slate-200 bg-white p-3 text-sm text-slate-900 shadow-lg dark:border-slate-700 dark:bg-slate-800 dark:text-slate-100">
      <p className="break-words font-semibold">{task.name}</p>
      <p className="mt-1">
        AI exposure score: <span className="font-bold">{task.score}</span>
      </p>
      <p
        className={`mt-2 inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-semibold ${style.badge}`}
      >
        <span aria-hidden="true">{style.icon}</span>
        {task.category}
      </p>
    </div>
  );
}

export function TaskScoreBars({
  tasks,
  title = "AI Exposure Score by Task",
}: TaskScoreBarsProps) {
  const sortedTasks = [...tasks]
    .filter((task) => Number.isFinite(task.score))
    .sort((a, b) => b.score - a.score);

  const chartHeight = Math.max(200, sortedTasks.length * ROW_HEIGHT + 40);

  const summary =
    sortedTasks.length === 0
      ? "No tasks to display."
      : `Horizontal bar chart of ${sortedTasks.length} ${
          sortedTasks.length === 1 ? "task" : "tasks"
        }, sorted from highest to lowest AI exposure score. Highest: ${
          sortedTasks[0].name
        } with a score of ${sortedTasks[0].score}.`;

  return (
    <section
      aria-labelledby="task-score-bars-heading"
      aria-describedby="task-score-bars-description"
      className="rounded-2xl border border-slate-200 bg-white p-4 text-slate-900 shadow-sm dark:border-slate-800 dark:bg-slate-900 dark:text-slate-100 md:p-6"
    >
      <h2
        id="task-score-bars-heading"
        className="text-xl font-bold tracking-tight"
      >
        {title}
      </h2>

      <p
        id="task-score-bars-description"
        className="mt-1 text-sm text-slate-600 dark:text-slate-400"
      >
        Tasks are sorted from the highest to the lowest AI exposure score.
        Hover over a bar to see the full task name and category.
      </p>

      {sortedTasks.length === 0 ? (
        <div
          role="status"
          className="mt-4 rounded-xl border border-dashed border-slate-300 bg-slate-50 p-8 text-center dark:border-slate-700 dark:bg-slate-800"
        >
          <p className="font-semibold text-slate-800 dark:text-slate-200">
            No tasks to display
          </p>
          <p className="mt-1 text-sm text-slate-600 dark:text-slate-400">
            The score chart appears once task data is available.
          </p>
        </div>
      ) : (
        <>
          <ul className="mt-4 flex flex-wrap gap-2">
            {CATEGORIES.map((category) => {
              const style = CATEGORY_STYLES[category];

              return (
                <li
                  key={category}
                  className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-semibold ${style.badge}`}
                >
                  <span aria-hidden="true">{style.icon}</span>
                  {category}
                </li>
              );
            })}
          </ul>

          <div
            role="img"
            aria-label={`${title}. ${summary}`}
            className="mt-4 w-full"
            style={{ height: chartHeight }}
          >
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={sortedTasks}
                layout="vertical"
                margin={{ top: 5, right: 40, bottom: 5, left: 0 }}
              >
                <CartesianGrid
                  horizontal={false}
                  stroke="#475569"
                  strokeOpacity={0.4}
                />

                <XAxis
                  type="number"
                  domain={[0, "auto"]}
                  tick={{ fontSize: 12, fill: "#94a3b8" }}
                  axisLine={{ stroke: "#64748b" }}
                  tickLine={{ stroke: "#64748b" }}
                  allowDecimals={false}
                />

                <YAxis
                  type="category"
                  dataKey="name"
                  width={150}
                  interval={0}
                  axisLine={{ stroke: "#64748b" }}
                  tickLine={{ stroke: "#64748b" }}
                  tick={<TaskNameTick />}
                />

                <Tooltip
                  cursor={{ fill: "#64748b", fillOpacity: 0.15 }}
                  content={<ScoreTooltip />}
                />

                <Bar
                  dataKey="score"
                  radius={[0, 4, 4, 0]}
                  isAnimationActive={false}
                >
                  {sortedTasks.map((task) => (
                    <Cell
                      key={task.id}
                      fill={CATEGORY_STYLES[task.category].color}
                    />
                  ))}

                  <LabelList
                    dataKey="score"
                    position="right"
                    style={{
                      fontSize: 12,
                      fill: "#94a3b8",
                      fontWeight: 600,
                    }}
                  />
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>

          <ul className="sr-only">
            {sortedTasks.map((task) => (
              <li key={task.id}>
                {task.name}: score {task.score}, {task.category}
              </li>
            ))}
          </ul>
        </>
      )}
    </section>
  );
}
