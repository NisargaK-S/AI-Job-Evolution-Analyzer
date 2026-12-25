
import { describe, it, expect, vi } from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";
import ComparePage from "./page";

// Keep these tests focused on the Compare page.
vi.mock("@/components/layout/Navbar", () => ({
  Navbar: () => <nav>Navbar</nav>,
}));

vi.mock("@/components/layout/Footer", () => ({
  Footer: () => <footer>Footer</footer>,
}));
vi.mock("@/lib/api", () => ({
  analyzeOccupation: vi.fn(() => new Promise(() => {})),
  createAnalyzeRequest: vi.fn((input: unknown) => input),
  ApiError: class ApiError extends Error {},
}));

describe("Compare Page", () => {
  it("renders the Compare Jobs heading and button", () => {
    render(<ComparePage />);

    expect(
      screen.getByRole("heading", { name: "Compare Two Jobs" })
    ).toBeInTheDocument();

    expect(
      screen.getByRole("button", { name: "Compare Jobs" })
    ).toBeInTheDocument();
  });

  it("shows validation errors when job titles are empty", () => {
    render(<ComparePage />);

    fireEvent.click(screen.getByRole("button", { name: "Compare Jobs" }));

    expect(
      screen.getByText("Please enter a job title for both jobs before comparing.")
    ).toBeInTheDocument();

    expect(
      screen.getByText("Please enter a job title for Job A.")
    ).toBeInTheDocument();

    expect(
      screen.getByText("Please enter a job title for Job B.")
    ).toBeInTheDocument();
  });

  it("shows loading messages when both job titles are entered", () => {
  render(<ComparePage />);

  const titleInputs = screen.getAllByLabelText(/Job Title/);

  fireEvent.change(titleInputs[0], {
    target: { value: "Software Developer" },
  });

  fireEvent.change(titleInputs[1], {
    target: { value: "Data Analyst" },
  });

  fireEvent.click(screen.getByRole("button", { name: "Compare Jobs" }));

  expect(screen.getByText("Analyzing Job A...")).toBeInTheDocument();
  expect(screen.getByText("Analyzing Job B...")).toBeInTheDocument();
});

  it("resets both job forms and clears messages", () => {
    render(<ComparePage />);

    const titleInputs = screen.getAllByLabelText(/Job Title/);

    fireEvent.change(titleInputs[0], {
      target: { value: "Software Developer" },
    });

    fireEvent.change(titleInputs[1], {
      target: { value: "Data Analyst" },
    });

    fireEvent.click(screen.getByRole("button", { name: "Compare Jobs" }));

    fireEvent.click(screen.getByRole("button", { name: "Reset" }));

    expect(titleInputs[0]).toHaveValue("");
    expect(titleInputs[1]).toHaveValue("");

    expect(
      screen.queryByText(/Both jobs are ready to compare/)
    ).not.toBeInTheDocument();
  });

  it("adds and removes skills for Job A", () => {
    render(<ComparePage />);

    const skillInputs = screen.getAllByLabelText(/Skills/);

    fireEvent.change(skillInputs[0], {
      target: { value: "Java" },
    });

    fireEvent.click(screen.getAllByRole("button", { name: "Add" })[0]);

    expect(
      screen.getByRole("button", { name: "Remove Java from Job A" })
    ).toBeInTheDocument();

    fireEvent.click(
      screen.getByRole("button", { name: "Remove Java from Job A" })
    );

    expect(
      screen.queryByRole("button", { name: "Remove Java from Job A" })
    ).not.toBeInTheDocument();
  });
});
