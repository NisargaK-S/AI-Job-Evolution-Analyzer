
"use client";

import { useState } from "react";

export type TaskCategory =
  | "Highly Automatable"
  | "AI-augmented"
  | "Human-dependent";

export interface TaskTableItem {
  id: string;
  name: string;
  importance: number | null;
  score: number;
  category: TaskCategory;
}

type TaskTableProps = {
  tasks: TaskTableItem[];
};

type SortOrder = "none" | "desc" | "asc";

const CATEGORIES: TaskCategory[] = [
  "Highly Automatable",
  "AI-augmented",
  "Human-dependent",
];

const CATEGORY_STYLES: Record<TaskCategory, { badge: string; icon: string }> = {
  "Highly Automatable": {
    badge:
      "border-red-200 bg-red-50 text-red-800 dark:border-red-900 dark:bg-red-950 dark:text-red-300",
    icon: "▲",
  },
  "AI-augmented": {
    badge:
      "border-amber-200 bg-amber-50 text-amber-900 dark:border-amber-900 dark:bg-amber-950 dark:text-amber-300",
    icon: "◆",
  },
  "Human-dependent": {
    badge:
      "border-green-200 bg-green-50 text-green-800 dark:border-green-900 dark:bg-green-950 dark:text-green-300",
    icon: "●",
  },
};

export function TaskTable({ tasks }: TaskTableProps) {
  const [search, setSearch] = useState("");
  const [categoryFilter, setCategoryFilter] = useState<TaskCategory | "all">(
    "all"
  );
  const [sortOrder, setSortOrder] = useState<SortOrder>("none");

  const searchText = search.trim().toLowerCase();

  const filteredTasks = tasks.filter((task) => {
    const matchesSearch = task.name.toLowerCase().includes(searchText);
    const matchesCategory =
      categoryFilter === "all" || task.category === categoryFilter;

    return matchesSearch && matchesCategory;
  });

  const visibleTasks = [...filteredTasks];

  if (sortOrder === "asc") {
    visibleTasks.sort((a, b) => a.score - b.score);
  } else if (sortOrder === "desc") {
    visibleTasks.sort((a, b) => b.score - a.score);
  }

  const ariaSort =
    sortOrder === "asc"
      ? "ascending"
      : sortOrder === "desc"
        ? "descending"
        : "none";

  const hasActiveFilters = searchText !== "" || categoryFilter !== "all";

  const clearFilters = () => {
    setSearch("");
    setCategoryFilter("all");
    setSortOrder("none");
  };

  const controlClasses =
    "w-full rounded-lg border border-slate-300 bg-white px-4 py-2.5 text-sm text-slate-900 placeholder:text-slate-400 outline-none transition focus:border-blue-500 focus:ring-2 focus:ring-blue-100 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-100 dark:placeholder:text-slate-400 dark:focus:ring-blue-900";

  return (
    <section
      aria-labelledby="task-table-heading"
      className="rounded-2xl border border-slate-200 bg-white p-4 text-slate-900 shadow-sm dark:border-slate-800 dark:bg-slate-900 dark:text-slate-100 md:p-6"
    >
      <h2 id="task-table-heading" className="text-xl font-bold tracking-tight">
        Task Breakdown
      </h2>

      <div className="mt-4 grid gap-4 md:grid-cols-3">
        <div>
          <label
            htmlFor="task-search"
            className="mb-1 block text-sm font-semibold"
          >
            Search tasks
          </label>
          <input
            id="task-search"
            type="search"
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            placeholder="Search by task name"
            className={controlClasses}
          />
        </div>

        <div>
          <label
            htmlFor="task-category-filter"
            className="mb-1 block text-sm font-semibold"
          >
            Category
          </label>
          <select
            id="task-category-filter"
            value={categoryFilter}
            onChange={(event) =>
              setCategoryFilter(event.target.value as TaskCategory | "all")
            }
            className={controlClasses}
          >
            <option value="all">All categories</option>
            {CATEGORIES.map((category) => (
              <option key={category} value={category}>
                {category}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label
            htmlFor="task-sort"
            className="mb-1 block text-sm font-semibold"
          >
            Sort by AI exposure score
          </label>
          <select
            id="task-sort"
            value={sortOrder}
            onChange={(event) => setSortOrder(event.target.value as SortOrder)}
            className={controlClasses}
          >
            <option value="none">Original order</option>
            <option value="desc">Highest to lowest</option>
            <option value="asc">Lowest to highest</option>
          </select>
        </div>
      </div>

      <p
        role="status"
        aria-live="polite"
        className="mt-4 text-sm text-slate-600 dark:text-slate-400"
      >
        Showing {visibleTasks.length} of {tasks.length}{" "}
        {tasks.length === 1 ? "task" : "tasks"}
      </p>

      <div className="mt-3 overflow-x-auto rounded-xl border border-slate-200 dark:border-slate-700">
        <table className="w-full min-w-[640px] border-collapse text-left text-sm">
          <caption className="sr-only">
            Job tasks with importance, AI exposure score and category
          </caption>

          <thead className="bg-slate-50 text-slate-700 dark:bg-slate-800 dark:text-slate-200">
            <tr>
              <th scope="col" className="px-4 py-3 font-semibold">
                Task
              </th>
              <th scope="col" className="px-4 py-3 font-semibold">
                Importance
              </th>
              <th
                scope="col"
                aria-sort={ariaSort}
                className="px-4 py-3 font-semibold"
              >
                AI exposure score
              </th>
              <th scope="col" className="px-4 py-3 font-semibold">
                Category
              </th>
            </tr>
          </thead>

          <tbody className="divide-y divide-slate-200 dark:divide-slate-700">
            {visibleTasks.length === 0 ? (
              <tr>
                <td
                  colSpan={4}
                  className="px-4 py-8 text-center text-slate-600 dark:text-slate-400"
                >
                  {tasks.length === 0
                    ? "No tasks to display."
                    : "No tasks match your search or filter."}
                </td>
              </tr>
            ) : (
              visibleTasks.map((task) => {
                const style = CATEGORY_STYLES[task.category];

                return (
                  <tr
                    key={task.id}
                    className="align-top hover:bg-slate-50 dark:hover:bg-slate-800"
                  >
                    <th
                      scope="row"
                      className="max-w-md break-words px-4 py-3 font-medium text-slate-900 dark:text-slate-100"
                    >
                      {task.name}
                    </th>

                    <td className="px-4 py-3 text-slate-700 dark:text-slate-300">
                      {task.importance === null
                        ? "Not available"
                        : task.importance}
                    </td>

                    <td className="px-4 py-3 font-semibold text-slate-900 dark:text-slate-100">
                      {task.score}
                    </td>

                    <td className="px-4 py-3">
                      <span
                        className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-full border px-3 py-1 text-xs font-semibold ${style.badge}`}
                      >
                        <span aria-hidden="true">{style.icon}</span>
                        {task.category}
                      </span>
                    </td>
                  </tr>
                );
              })
            )}
          </tbody>
        </table>
      </div>

      {(hasActiveFilters || sortOrder !== "none") && (
        <button
          type="button"
          onClick={clearFilters}
          className="mt-4 rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-semibold text-slate-700 transition hover:bg-slate-50 focus:outline-none focus-visible:ring-2 focus-visible:ring-blue-500 focus-visible:ring-offset-2 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 dark:hover:bg-slate-700"
        >
          Clear search, filter and sort
        </button>
      )}
    </section>
  );
}
