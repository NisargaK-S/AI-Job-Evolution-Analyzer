
import { describe, it, expect } from "vitest";
import { render, screen } from "@testing-library/react";
import "@testing-library/jest-dom/vitest";

import {
  TaskScoreBars,
  type TaskScoreItem,
} from "./TaskScoreBars";

const mockTasks: TaskScoreItem[] = [
  {
    id: "1",
    name: "Data entry",
    score: 90,
    category: "Highly Automatable",
  },
  {
    id: "2",
    name: "Customer support",
    score: 60,
    category: "AI-augmented",
  },
  {
    id: "3",
    name: "Team leadership",
    score: 30,
    category: "Human-dependent",
  },
];

describe("TaskScoreBars component", () => {
  it("displays the default title", () => {
    render(<TaskScoreBars tasks={mockTasks} />);

    expect(
      screen.getByRole("heading", {
        name: "AI Exposure Score by Task",
      })
    ).toBeInTheDocument();
  });

  it("displays a custom title", () => {
    render(
      <TaskScoreBars
        tasks={mockTasks}
        title="My Score Analysis"
      />
    );

    expect(
      screen.getByRole("heading", {
        name: "My Score Analysis",
      })
    ).toBeInTheDocument();
  });

  it("displays all three task categories", () => {
    render(<TaskScoreBars tasks={mockTasks} />);

    expect(screen.getByText("Highly Automatable")).toBeInTheDocument();
    expect(screen.getByText("AI-augmented")).toBeInTheDocument();
    expect(screen.getByText("Human-dependent")).toBeInTheDocument();
  });

  it("displays tasks sorted by highest score first", () => {
    render(<TaskScoreBars tasks={mockTasks} />);

    const chart = screen.getByRole("img");

    expect(chart).toHaveAttribute(
      "aria-label",
      expect.stringContaining("Data entry with a score of 90")
    );
  });

  it("filters out tasks with invalid scores", () => {
    const tasksWithInvalidScore: TaskScoreItem[] = [
      ...mockTasks,
      {
        id: "4",
        name: "Invalid task",
        score: Number.NaN,
        category: "AI-augmented",
      },
    ];

    render(<TaskScoreBars tasks={tasksWithInvalidScore} />);

    const chart = screen.getByRole("img");

    expect(chart).toHaveAttribute(
      "aria-label",
      expect.stringContaining("3 tasks")
    );

    expect(chart).not.toHaveAttribute(
      "aria-label",
      expect.stringContaining("Invalid task")
    );
  });

  it("displays an empty message when no tasks are provided", () => {
    render(<TaskScoreBars tasks={[]} />);

    expect(screen.getByText("No tasks to display")).toBeInTheDocument();

    expect(
      screen.getByText(
        "The score chart appears once task data is available."
      )
    ).toBeInTheDocument();
  });

  it("displays singular task in the summary when only one task exists", () => {
    render(
      <TaskScoreBars
        tasks={[
          {
            id: "1",
            name: "Data entry",
            score: 90,
            category: "Highly Automatable",
          },
        ]}
      />
    );

    expect(screen.getByRole("img")).toHaveAttribute(
      "aria-label",
      expect.stringContaining("1 task")
    );
  });

  it("provides an accessible description for the chart", () => {
    render(<TaskScoreBars tasks={mockTasks} />);

    expect(
      screen.getByText(
        /Tasks are sorted from the highest to the lowest AI exposure score/
      )
    ).toBeInTheDocument();

    expect(screen.getByRole("img")).toHaveAttribute(
      "aria-label",
      expect.stringContaining("Horizontal bar chart")
    );
  });
});
