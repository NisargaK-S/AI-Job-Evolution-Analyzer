
import { describe, it, expect } from "vitest";
import { render, screen } from "@testing-library/react";
import "@testing-library/jest-dom/vitest";

import {
  CategoryDonut,
  type CategoryCounts,
} from "./CategoryDonut";

const mockCounts: CategoryCounts = {
  "Highly Automatable": 5,
  "AI-augmented": 3,
  "Human-dependent": 2,
};

describe("CategoryDonut component", () => {
  it("displays the default title", () => {
    render(<CategoryDonut counts={mockCounts} />);

    expect(
      screen.getByRole("heading", {
        name: "Task Category Distribution",
      })
    ).toBeInTheDocument();
  });

  it("displays a custom title", () => {
    render(
      <CategoryDonut
        counts={mockCounts}
        title="My Task Analysis"
      />
    );

    expect(
      screen.getByRole("heading", { name: "My Task Analysis" })
    ).toBeInTheDocument();
  });

  it("displays all three task categories", () => {
    render(<CategoryDonut counts={mockCounts} />);

    expect(screen.getByText("Highly Automatable")).toBeInTheDocument();
    expect(screen.getByText("AI-augmented")).toBeInTheDocument();
    expect(screen.getByText("Human-dependent")).toBeInTheDocument();
  });

  it("displays correct counts and percentages", () => {
    render(<CategoryDonut counts={mockCounts} />);

    expect(screen.getByText("5")).toBeInTheDocument();
    expect(screen.getByText("3")).toBeInTheDocument();
    expect(screen.getByText("2")).toBeInTheDocument();

    expect(screen.getByText("(50%)")).toBeInTheDocument();
    expect(screen.getByText("(30%)")).toBeInTheDocument();
    expect(screen.getByText("(20%)")).toBeInTheDocument();
  });

  it("displays the total number of tasks", () => {
    render(<CategoryDonut counts={mockCounts} />);

    expect(
      screen.getByRole("img", {
        name: /Task Category Distribution/,
      })
    ).toBeInTheDocument();

    expect(
      screen.getByText("10", { selector: "span" })
    ).toBeInTheDocument();
  });

  it("displays an empty message when all counts are zero", () => {
    const emptyCounts: CategoryCounts = {
      "Highly Automatable": 0,
      "AI-augmented": 0,
      "Human-dependent": 0,
    };

    render(<CategoryDonut counts={emptyCounts} />);

    expect(screen.getByText("No tasks to display")).toBeInTheDocument();

    expect(
      screen.getByText(
        "The category chart appears once task data is available."
      )
    ).toBeInTheDocument();
  });

  it("handles negative and invalid counts safely", () => {
    const invalidCounts: CategoryCounts = {
      "Highly Automatable": -5,
      "AI-augmented": Number.NaN,
      "Human-dependent": 0,
    };

    render(<CategoryDonut counts={invalidCounts} />);

    expect(screen.getByText("No tasks to display")).toBeInTheDocument();
  });

  it("displays singular task when the count is one", () => {
    render(
      <CategoryDonut
        counts={{
          "Highly Automatable": 1,
          "AI-augmented": 0,
          "Human-dependent": 0,
        }}
      />
    );

    expect(
      screen.getAllByText("task", { exact: true })
    ).toHaveLength(2);

    expect(
      screen.getByRole("img", {
        name: /Highly Automatable: 1 task \(100%\)/,
      })
    ).toBeInTheDocument();
  });
});
