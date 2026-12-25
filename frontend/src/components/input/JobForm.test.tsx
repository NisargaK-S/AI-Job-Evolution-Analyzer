import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { describe, it, expect, vi } from "vitest";
import { JobForm } from "./JobForm";
import { matchOccupation } from "@/lib/api";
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

  matchOccupation: vi.fn().mockResolvedValue({
    resolution: {
      needsConfirmation: false,
      onetCode: "15-1252.00",
      onetTitle: "Software Developers",
      candidates: [],
    },
  }),

  getTitles: vi.fn().mockResolvedValue({
    suggestions: [
      { onetCode: "15-2051.00", onetTitle: "Data Analyst" },
      { onetCode: "15-2051.00", onetTitle: "Data Scientist" },
    ],
  }),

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

  it("shows job title suggestions", async () => {
  render(<JobForm />);

  fireEvent.change(screen.getByLabelText(/job title/i), {
    target: { value: "Data" },
  });

  expect(
    await screen.findByRole("option", { name: "Data Analyst" })
  ).toBeInTheDocument();

  expect(
    await screen.findByRole("option", { name: "Data Scientist" })
  ).toBeInTheDocument();
});
  it("selects a job title suggestion", async () => {
    render(<JobForm />);

    fireEvent.change(screen.getByLabelText(/job title/i), {
      target: { value: "Data" },
    });

    fireEvent.mouseDown(
  await screen.findByRole("option", { name: "Data Analyst" })
);

    expect(screen.getByLabelText(/job title/i)).toHaveValue("Data Analyst");
  });
    it("saves the job description and skills", async () => {render(<JobForm />);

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
  it("asks the user to confirm an occupation when multiple matches are returned", async () => {
    vi.mocked(matchOccupation).mockResolvedValueOnce({
      resolution: {
        needsConfirmation: true,
        onetCode: null,
        onetTitle: null,
        candidates: [
          {
            onetCode: "25-2031.00",
            onetTitle: "Secondary School Teachers",
            similarityScore: 0.92,
            explanation: "Teaches students at secondary school level.",
          },
          {
            onetCode: "25-2021.00",
            onetTitle: "Elementary School Teachers",
            similarityScore: 0.85,
            explanation: "Teaches students at elementary school level.",
          },
        ],
      },
    } as Awaited<ReturnType<typeof matchOccupation>>);

    render(<JobForm />);

    fireEvent.change(screen.getByLabelText(/job title/i), {
      target: { value: "Teacher" },
    });

    fireEvent.click(screen.getByRole("button", { name: /analyze my job/i }));

    expect(
      await screen.findByText("Secondary School Teachers")
    ).toBeInTheDocument();

    expect(
      screen.getByText("Elementary School Teachers")
    ).toBeInTheDocument();

    expect(
  screen.getByRole("button", { name: /secondary school teachers/i })
).toBeInTheDocument();

expect(
  screen.getByRole("button", { name: /elementary school teachers/i })
).toBeInTheDocument();

expect(
  screen.getByRole("button", { name: /continue with custom job title/i })
).toBeInTheDocument();
  });
});