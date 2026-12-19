
import { describe, it, expect } from "vitest";
import { render, screen } from "@testing-library/react";
import "@testing-library/jest-dom/vitest";

import { PageContainer } from "./PageContainer";

describe("PageContainer component", () => {
  it("renders its children correctly", () => {
    render(
      <PageContainer>
        <h1>Welcome to Job Analyzer</h1>
      </PageContainer>
    );

    expect(
      screen.getByRole("heading", { name: "Welcome to Job Analyzer" })
    ).toBeInTheDocument();
  });

  it("applies its default layout classes", () => {
    render(<PageContainer>Page content</PageContainer>);

    expect(screen.getByText("Page content")).toHaveClass(
      "min-h-screen",
      "max-w-7xl",
      "mx-auto"
    );
  });

  it("accepts custom CSS classes", () => {
    render(
      <PageContainer className="custom-layout">
        Custom page
      </PageContainer>
    );

    expect(screen.getByText("Custom page")).toHaveClass(
      "custom-layout"
    );
  });
});
