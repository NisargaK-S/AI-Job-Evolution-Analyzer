
import { describe, it, expect, vi } from "vitest";
import {
  render,
  screen,
  fireEvent,
} from "@testing-library/react";
import "@testing-library/jest-dom/vitest";

import {
  TaskDetailDrawer,
  type TaskDetail,
} from "./TaskDetailDrawer";

const mockTask: TaskDetail = {
  id: "1",
  name: "Analyze customer data",
  explanation: "AI can identify patterns in large datasets.",
  importance: 8,
  score: 85,
  category: "Highly Automatable",
  ratings: {
    technical: 9,
    manual: 3,
    judgment: 5,
  },
  source: "Industry research",
  evidence: "Data analysis tools can automate repetitive analysis.",
};

describe("TaskDetailDrawer component", () => {
  it("displays the drawer when it is open", () => {
    render(
      <TaskDetailDrawer
        isOpen={true}
        onClose={vi.fn()}
        task={mockTask}
      />
    );

    expect(screen.getByRole("dialog")).toBeInTheDocument();
    expect(screen.getByText("Analyze customer data")).toBeInTheDocument();
  });

  it("does not display the drawer when it is closed", () => {
    render(
      <TaskDetailDrawer
        isOpen={false}
        onClose={vi.fn()}
        task={mockTask}
      />
    );

    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });

  it("displays task score, importance and explanation", () => {
    render(
      <TaskDetailDrawer
        isOpen={true}
        onClose={vi.fn()}
        task={mockTask}
      />
    );

    expect(screen.getByText("AI exposure score")).toBeInTheDocument();
    expect(screen.getByText("85")).toBeInTheDocument();
    expect(screen.getByText("Importance")).toBeInTheDocument();
    expect(screen.getByText("8")).toBeInTheDocument();
    expect(
      screen.getByText("AI can identify patterns in large datasets.")
    ).toBeInTheDocument();
  });

  it("displays technical, manual and judgment ratings", () => {
    render(
      <TaskDetailDrawer
        isOpen={true}
        onClose={vi.fn()}
        task={mockTask}
      />
    );

    expect(screen.getByText("Technical (T)")).toBeInTheDocument();
    expect(screen.getByText("Manual (M)")).toBeInTheDocument();
    expect(screen.getByText("Judgment (J)")).toBeInTheDocument();
    expect(screen.getByText("9")).toBeInTheDocument();
    expect(screen.getByText("3")).toBeInTheDocument();
    expect(screen.getByText("5")).toBeInTheDocument();
  });

  it("displays source and evidence information", () => {
    render(
      <TaskDetailDrawer
        isOpen={true}
        onClose={vi.fn()}
        task={mockTask}
      />
    );

    expect(screen.getByText(/Industry research/)).toBeInTheDocument();
    expect(
      screen.getByText(
        "Data analysis tools can automate repetitive analysis."
      )
    ).toBeInTheDocument();
  });

  it("displays fallback messages when optional information is missing", () => {
    const taskWithoutOptionalInfo: TaskDetail = {
      ...mockTask,
      importance: null,
      explanation: null,
      ratings: null,
      source: null,
      evidence: null,
    };

    render(
      <TaskDetailDrawer
        isOpen={true}
        onClose={vi.fn()}
        task={taskWithoutOptionalInfo}
      />
    );

    expect(screen.getByText("Not available")).toBeInTheDocument();
    expect(
      screen.getByText("No explanation is available for this task.")
    ).toBeInTheDocument();
    expect(
      screen.getByText("Ratings are not available for this task.")
    ).toBeInTheDocument();
    expect(
      screen.getByText("No source or evidence is available for this task.")
    ).toBeInTheDocument();
  });

  it("closes when the Close button is clicked", () => {
    const onClose = vi.fn();

    render(
      <TaskDetailDrawer
        isOpen={true}
        onClose={onClose}
        task={mockTask}
      />
    );

    fireEvent.click(
      screen.getByRole("button", { name: "Close" })
    );

    expect(onClose).toHaveBeenCalledTimes(1);
  });

  it("closes when the Escape key is pressed", () => {
    const onClose = vi.fn();

    render(
      <TaskDetailDrawer
        isOpen={true}
        onClose={onClose}
        task={mockTask}
      />
    );

    fireEvent.keyDown(document, { key: "Escape" });

    expect(onClose).toHaveBeenCalledTimes(1);
  });

  it("does not display the drawer when task is null", () => {
    render(
      <TaskDetailDrawer
        isOpen={true}
        onClose={vi.fn()}
        task={null}
      />
    );

    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });
});
