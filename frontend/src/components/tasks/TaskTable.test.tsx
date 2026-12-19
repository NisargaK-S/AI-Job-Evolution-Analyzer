
import { describe, it, expect } from "vitest";
import { render, screen, within, fireEvent } from "@testing-library/react";
import "@testing-library/jest-dom/vitest";

import { TaskTable, type TaskTableItem } from "./TaskTable";

const mockTasks: TaskTableItem[] = [
  {
    id: "1",
    name: "Analyze customer data",
    importance: 5,
    score: 85,
    category: "Highly Automatable",
  },
  {
    id: "2",
    name: "Communicate with customers",
    importance: 4,
    score: 35,
    category: "Human-dependent",
  },
  {
    id: "3",
    name: "Prepare reports",
    importance: null,
    score: 60,
    category: "AI-augmented",
  },
];

describe("TaskTable component", () => {
  it("displays all supplied tasks", () => {
    render(<TaskTable tasks={mockTasks} />);

    expect(screen.getByText("Analyze customer data")).toBeInTheDocument();
    expect(screen.getByText("Communicate with customers")).toBeInTheDocument();
    expect(screen.getByText("Prepare reports")).toBeInTheDocument();
    expect(screen.getByText("Showing 3 of 3 tasks")).toBeInTheDocument();
  });

  it("displays unavailable importance when importance is null", () => {
    render(<TaskTable tasks={mockTasks} />);

    expect(screen.getByText("Not available")).toBeInTheDocument();
  });

  it("filters tasks using the search input", () => {
    render(<TaskTable tasks={mockTasks} />);

    fireEvent.change(screen.getByLabelText("Search tasks"), {
      target: { value: "customer" },
    });

    expect(screen.getByText("Analyze customer data")).toBeInTheDocument();
    expect(screen.getByText("Communicate with customers")).toBeInTheDocument();
    expect(screen.queryByText("Prepare reports")).not.toBeInTheDocument();
    expect(screen.getByText("Showing 2 of 3 tasks")).toBeInTheDocument();
  });

  it("filters tasks by category", () => {
    render(<TaskTable tasks={mockTasks} />);

    fireEvent.change(screen.getByLabelText("Category"), {
      target: { value: "AI-augmented" },
    });

    expect(screen.getByText("Prepare reports")).toBeInTheDocument();
    expect(screen.queryByText("Analyze customer data")).not.toBeInTheDocument();
    expect(screen.getByText("Showing 1 of 3 tasks")).toBeInTheDocument();
  });

  it("sorts tasks from highest to lowest score", () => {
    render(<TaskTable tasks={mockTasks} />);

    fireEvent.change(screen.getByLabelText("Sort by AI exposure score"), {
      target: { value: "desc" },
    });

    const rows = screen.getAllByRole("row");

    expect(within(rows[1]).getByText("Analyze customer data")).toBeInTheDocument();
    expect(within(rows[2]).getByText("Prepare reports")).toBeInTheDocument();
    expect(within(rows[3]).getByText("Communicate with customers")).toBeInTheDocument();
  });

  it("sorts tasks from lowest to highest score", () => {
    render(<TaskTable tasks={mockTasks} />);

    fireEvent.change(screen.getByLabelText("Sort by AI exposure score"), {
      target: { value: "asc" },
    });

    const rows = screen.getAllByRole("row");

    expect(within(rows[1]).getByText("Communicate with customers")).toBeInTheDocument();
    expect(within(rows[2]).getByText("Prepare reports")).toBeInTheDocument();
    expect(within(rows[3]).getByText("Analyze customer data")).toBeInTheDocument();
  });

  it("shows an empty message when there are no tasks", () => {
    render(<TaskTable tasks={[]} />);

    expect(screen.getByText("No tasks to display.")).toBeInTheDocument();
    expect(screen.getByText("Showing 0 of 0 tasks")).toBeInTheDocument();
  });

  it("shows a message when search has no matching tasks", () => {
    render(<TaskTable tasks={mockTasks} />);

    fireEvent.change(screen.getByLabelText("Search tasks"), {
      target: { value: "astronaut" },
    });

    expect(
      screen.getByText("No tasks match your search or filter.")
    ).toBeInTheDocument();
  });

  it("clears search, category filter and sorting", () => {
    render(<TaskTable tasks={mockTasks} />);

    fireEvent.change(screen.getByLabelText("Search tasks"), {
      target: { value: "customer" },
    });

    fireEvent.change(screen.getByLabelText("Category"), {
      target: { value: "Human-dependent" },
    });

    fireEvent.change(screen.getByLabelText("Sort by AI exposure score"), {
      target: { value: "desc" },
    });

    fireEvent.click(
      screen.getByRole("button", {
        name: "Clear search, filter and sort",
      })
    );

    expect(screen.getByText("Showing 3 of 3 tasks")).toBeInTheDocument();
    expect(screen.getByText("Analyze customer data")).toBeInTheDocument();
    expect(screen.getByText("Prepare reports")).toBeInTheDocument();
  });
});
