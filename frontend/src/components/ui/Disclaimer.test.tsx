
import { describe, it, expect } from "vitest";
import { render, screen } from "@testing-library/react";
import "@testing-library/jest-dom/vitest";

import { Disclaimer } from "./Disclaimer";

describe("Disclaimer component", () => {
  it("displays the default disclaimer text", () => {
    render(<Disclaimer />);

    expect(screen.getByRole("note")).toBeInTheDocument();
    expect(
      screen.getByText(/Results are AI exposure estimates/)
    ).toBeInTheDocument();
  });

  it("displays custom disclaimer text", () => {
    render(<Disclaimer>Custom disclaimer message.</Disclaimer>);

    expect(
      screen.getByText("Custom disclaimer message.")
    ).toBeInTheDocument();
  });

  it("displays the Disclaimer heading", () => {
    render(<Disclaimer />);

    expect(screen.getByText("Disclaimer:")).toBeInTheDocument();
  });
});
