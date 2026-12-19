
import { describe, it, expect } from "vitest";
import { render, screen } from "@testing-library/react";
import "@testing-library/jest-dom/vitest";

import { Card } from "./Card";

describe("Card component", () => {
  it("renders its children correctly", () => {
    render(
      <Card>
        <h2>Job Analysis</h2>
      </Card>
    );

    expect(
      screen.getByRole("heading", { name: "Job Analysis" })
    ).toBeInTheDocument();
  });

  it("applies its default card styling", () => {
    render(<Card>Card content</Card>);

    expect(screen.getByText("Card content")).toHaveClass(
      "rounded-2xl",
      "border",
      "shadow-sm"
    );
  });

  it("accepts a custom className", () => {
    render(<Card className="custom-card">Custom content</Card>);

    expect(screen.getByText("Custom content")).toHaveClass(
      "custom-card"
    );
  });
});
