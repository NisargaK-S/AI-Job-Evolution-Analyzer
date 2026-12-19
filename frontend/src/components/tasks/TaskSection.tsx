"use client";

import { useMemo, useState } from "react";

import {
  TaskTable,
  type TaskTableItem,
} from "@/components/tasks/TaskTable";

import {
  CategoryDonut,
  type CategoryCounts,
} from "@/components/tasks/CategoryDonut";

import {
  TaskScoreBars,
  type TaskScoreItem,
} from "@/components/tasks/TaskScoreBars";

import {
  TaskDetailDrawer,
  type TaskDetail,
} from "@/components/tasks/TaskDetailDrawer";

type TaskSectionProps = {
  tasks: TaskDetail[];
};

export function TaskSection({ tasks }: TaskSectionProps) {
  const [selectedTask, setSelectedTask] = useState<TaskDetail | null>(null);

  const categoryCounts = useMemo<CategoryCounts>(
    () => ({
      "Highly Automatable": tasks.filter(
        (task) => task.category === "Highly Automatable"
      ).length,

      "AI-augmented": tasks.filter(
        (task) => task.category === "AI-augmented"
      ).length,

      "Human-dependent": tasks.filter(
        (task) => task.category === "Human-dependent"
      ).length,
    }),
    [tasks]
  );

  const tableTasks: TaskTableItem[] = tasks.map((task) => ({
    id: task.id,
    name: task.name,
    importance: task.importance,
    score: task.score,
    category: task.category,
  }));

  const scoreTasks: TaskScoreItem[] = tasks.map((task) => ({
    id: task.id,
    name: task.name,
    score: task.score,
    category: task.category,
  }));

  return (
    <section aria-label="Task analysis" className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-slate-100">
          Task Analysis
        </h2>

        <p className="mt-2 text-sm leading-6 text-slate-600 dark:text-slate-400">
          Explore how AI may affect individual tasks in this occupation.
          Select a task below to view its detailed analysis and evidence.
        </p>
      </div>

      <TaskTable tasks={tableTasks} />

      <CategoryDonut counts={categoryCounts} />

      <TaskScoreBars tasks={scoreTasks} />

      <section
        aria-labelledby="task-details-heading"
        className="rounded-2xl border border-slate-200 bg-white p-4 text-slate-900 shadow-sm dark:border-slate-800 dark:bg-slate-900 dark:text-slate-100 md:p-6"
      >
        <h2
          id="task-details-heading"
          className="text-xl font-bold tracking-tight"
        >
          Explore Individual Tasks
        </h2>

        {tasks.length === 0 ? (
          <p className="mt-3 text-sm text-slate-600 dark:text-slate-400">
            No task details are currently available.
          </p>
        ) : (
          <ul className="mt-4 space-y-2">
            {tasks.map((task) => (
              <li
                key={task.id}
                className="flex flex-col justify-between gap-3 rounded-xl border border-slate-200 p-3 dark:border-slate-700 sm:flex-row sm:items-center"
              >
                <span className="break-words text-sm font-medium">
                  {task.name}
                </span>

                <button
                  type="button"
                  onClick={() => setSelectedTask(task)}
                  className="shrink-0 rounded-lg border border-blue-200 px-3 py-2 text-sm font-semibold text-blue-700 transition hover:bg-blue-50 focus:outline-none focus-visible:ring-2 focus-visible:ring-blue-500 dark:border-blue-900 dark:text-blue-400 dark:hover:bg-blue-950"
                >
                  View details
                </button>
              </li>
            ))}
          </ul>
        )}
      </section>

      <TaskDetailDrawer
        isOpen={selectedTask !== null}
        onClose={() => setSelectedTask(null)}
        task={selectedTask}
      />
    </section>
  );
}