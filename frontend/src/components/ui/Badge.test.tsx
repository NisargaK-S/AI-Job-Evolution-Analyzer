
import { describe, it, expect } from "vitest";
import { render, screen } from "@testing-library/react";
import "@testing-library/jest-dom/vitest";

import { Badge } from "./Badge";

describe("Badge component", () => {
  it("displays the text passed as children", () => {
    render(<Badge>Highly Automatable</Badge>);

    expect(screen.getByText("Highly Automatable")).toBeInTheDocument();
  });

  it("uses the gray variant by default", () => {
    render(<Badge>Default Badge</Badge>);

    expect(screen.getByText("Default Badge")).toHaveClass(
      "bg-slate-100"
    );
  });

  it("applies the green variant when requested", () => {
    render(<Badge variant="green">Low Risk</Badge>);

    expect(screen.getByText("Low Risk")).toHaveClass(
      "bg-green-100"
    );
  });
});
