import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { describe, it, expect, vi } from "vitest";
import { JobForm } from "./JobForm";

const mocks = vi.hoisted(() => ({
  setAnalysisInput: vi.fn(),
  setAnalysisResult: vi.fn(),
  push: vi.fn(),
}));

vi.mock("next/navigation", () => ({
  useRouter: () => ({
    push: mocks.push,
  }),
}));

vi.mock("@/context/AnalysisContext", () => ({
  useAnalysis: () => ({
    setAnalysisInput: mocks.setAnalysisInput,
    setAnalysisResult: mocks.setAnalysisResult,
    analysisInput: null,
  }),
}));

vi.mock("@/lib/api", () => ({
  analyzeOccupation: vi.fn().mockRejectedValue(new Error("Test API error")),
  createAnalyzeRequest: vi.fn((input) => input),
  ApiError: class ApiError extends Error {},
}));

describe("JobForm", () => {
  it("renders all main form fields", () => {
    render(<JobForm />);

    expect(screen.getByLabelText(/job title/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/job description/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/your skills/i)).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: /analyze my job/i })
    ).toBeInTheDocument();
  });

  it("shows validation when job title is empty", async () => {
    render(<JobForm />);

    fireEvent.click(screen.getByRole("button", { name: /analyze my job/i }));

    expect(
      await screen.findByText("Please enter a job title.")
    ).toBeInTheDocument();

    expect(mocks.setAnalysisInput).not.toHaveBeenCalled();
  });

  it("saves a valid job title", async () => {
    render(<JobForm />);

    fireEvent.change(screen.getByLabelText(/job title/i), {
      target: { value: "Software Developer" },
    });

    fireEvent.click(screen.getByRole("button", { name: /analyze my job/i }));

    await waitFor(() => {
      expect(mocks.setAnalysisInput).toHaveBeenCalledWith({
        jobTitle: "Software Developer",
        description: undefined,
        skills: [],
      });
    });
  });

  it("trims whitespace from the job title", async () => {
    render(<JobForm />);

    fireEvent.change(screen.getByLabelText(/job title/i), {
      target: { value: "  Data Analyst  " },
    });

    fireEvent.click(screen.getByRole("button", { name: /analyze my job/i }));

    await waitFor(() => {
      expect(mocks.setAnalysisInput).toHaveBeenCalledWith(
        expect.objectContaining({
          jobTitle: "Data Analyst",
        })
      );
    });
  });

  it("adds a skill", () => {
    render(<JobForm />);

    fireEvent.change(screen.getByLabelText(/your skills/i), {
      target: { value: "Java" },
    });

    fireEvent.click(screen.getByRole("button", { name: /^add$/i }));

    expect(screen.getByText("Java")).toBeInTheDocument();
  });

  it("does not add duplicate skills with different casing", () => {
    render(<JobForm />);

    const skillInput = screen.getByLabelText(/your skills/i);
    const addButton = screen.getByRole("button", { name: /^add$/i });

    fireEvent.change(skillInput, { target: { value: "Java" } });
    fireEvent.click(addButton);

    fireEvent.change(skillInput, { target: { value: "java" } });
    fireEvent.click(addButton);

    expect(screen.getAllByText("Java")).toHaveLength(1);
  });

  it("removes an added skill", () => {
    render(<JobForm />);

    fireEvent.change(screen.getByLabelText(/your skills/i), {
      target: { value: "Python" },
    });

    fireEvent.click(screen.getByRole("button", { name: /^add$/i }));

    fireEvent.click(screen.getByRole("button", { name: /remove python/i }));

    expect(screen.queryByText("Python")).not.toBeInTheDocument();
  });

  it("shows job title suggestions", () => {
    render(<JobForm />);

    fireEvent.change(screen.getByLabelText(/job title/i), {
      target: { value: "Data" },
    });

    expect(
      screen.getByRole("option", { name: "Data Analyst" })
    ).toBeInTheDocument();

    expect(
      screen.getByRole("option", { name: "Data Scientist" })
    ).toBeInTheDocument();
  });

  it("selects a job title suggestion", () => {
    render(<JobForm />);

    fireEvent.change(screen.getByLabelText(/job title/i), {
      target: { value: "Data" },
    });

    fireEvent.mouseDown(
      screen.getByRole("option", { name: "Data Analyst" })
    );

    expect(screen.getByLabelText(/job title/i)).toHaveValue("Data Analyst");
  });

  it("saves the job description and skills", async () => {
    render(<JobForm />);

    fireEvent.change(screen.getByLabelText(/job title/i), {
      target: { value: "AI Engineer" },
    });

    fireEvent.change(screen.getByLabelText(/job description/i), {
      target: { value: "Build machine learning applications" },
    });

    fireEvent.change(screen.getByLabelText(/your skills/i), {
      target: { value: "Python" },
    });

    fireEvent.click(screen.getByRole("button", { name: /^add$/i }));

    fireEvent.click(screen.getByRole("button", { name: /analyze my job/i }));

    await waitFor(() => {
      expect(mocks.setAnalysisInput).toHaveBeenCalledWith({
        jobTitle: "AI Engineer",
        description: "Build machine learning applications",
        skills: ["Python"],
      });
    });
  });
});