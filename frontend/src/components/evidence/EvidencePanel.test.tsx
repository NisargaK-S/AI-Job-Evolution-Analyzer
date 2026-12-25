
import { describe, it, expect } from "vitest";
import { render, screen } from "@testing-library/react";
import "@testing-library/jest-dom/vitest";

import {
  EvidencePanel,
  type EvidenceData,
} from "./EvidencePanel";

const mockEvidence: EvidenceData = {
  officialSources: 12,
  supplementarySources: 5,
  tasksWithImportance: 10,
  ragRetrieved: 8,
  ragUsedForSupplementation: true,
  ragUsedForClassification: false,
  scoringMode: "O*NET Importance-weighted",
};

describe("EvidencePanel component", () => {
  it("displays the default title", () => {
    render(<EvidencePanel evidence={mockEvidence} />);

    expect(
      screen.getByRole("heading", {
        name: "Evidence and Coverage",
      })
    ).toBeInTheDocument();
  });

  it("displays a custom title", () => {
    render(
      <EvidencePanel
        evidence={mockEvidence}
        title="Analysis Evidence"
      />
    );

    expect(
      screen.getByRole("heading", {
        name: "Analysis Evidence",
      })
    ).toBeInTheDocument();
  });

  it("displays all evidence labels and values", () => {
    render(<EvidencePanel evidence={mockEvidence} />);

    expect(screen.getByText("Official sources")).toBeInTheDocument();
    expect(screen.getByText("Supplementary sources")).toBeInTheDocument();
    expect(screen.getByText("Tasks with importance ratings")).toBeInTheDocument();
    expect(screen.getByText("RAG documents retrieved")).toBeInTheDocument();
    expect(screen.getByText("RAG used for supplementation")).toBeInTheDocument();
    expect(screen.getByText("RAG used for classification")).toBeInTheDocument();
    expect(screen.getByText("Scoring mode")).toBeInTheDocument();

    expect(screen.getByText("12")).toBeInTheDocument();
    expect(screen.getByText("5")).toBeInTheDocument();
    expect(screen.getByText("10")).toBeInTheDocument();
    expect(screen.getByText("8")).toBeInTheDocument();
    expect(screen.getByText("O*NET Importance-weighted")).toBeInTheDocument();
  });

  it("displays separate RAG usage statuses", () => {
    render(<EvidencePanel evidence={mockEvidence} />);

    expect(screen.getByText("Yes")).toBeInTheDocument();
    expect(screen.getByText("No")).toBeInTheDocument();
  });

  it("displays a warning when no evidence sources are reported", () => {
    render(
      <EvidencePanel
        evidence={{
          officialSources: 0,
          supplementarySources: 0,
        }}
      />
    );

    expect(screen.getByRole("status")).toHaveTextContent(
      "No official or supplementary sources were reported"
    );
  });

  it("handles missing evidence values", () => {
    render(<EvidencePanel evidence={{}} />);

    expect(screen.getAllByText("Not available").length).toBeGreaterThan(0);
  });

  it("handles invalid and negative counts safely", () => {
    render(
      <EvidencePanel
        evidence={{
          officialSources: -3,
          supplementarySources: Number.NaN,
          tasksWithImportance: -1,
          ragRetrieved: -5,
        }}
      />
    );

    expect(screen.getAllByText("Not available").length).toBeGreaterThan(0);
  });

  it("displays a note when no documents were retrieved", () => {
    render(
      <EvidencePanel
        evidence={{
          ragRetrieved: 0,
        }}
      />
    );

    expect(
      screen.getByText("No supporting documents were retrieved.")
    ).toBeInTheDocument();
  });

  it("shows that retrieved documents were not used when both usage flags are false", () => {
    render(
      <EvidencePanel
        evidence={{
          ragRetrieved: 5,
          ragUsedForSupplementation: false,
          ragUsedForClassification: false,
        }}
      />
    );

    expect(screen.getAllByText("No").length).toBe(2);
  });

  it("handles unavailable RAG usage information", () => {
    render(
      <EvidencePanel
        evidence={{
          ragRetrieved: 5,
        }}
      />
    );

    expect(screen.getAllByText("Not available").length).toBeGreaterThan(0);
  });
});
