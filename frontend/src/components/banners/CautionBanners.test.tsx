
import { describe, it, expect } from "vitest";
import { render, screen } from "@testing-library/react";
import "@testing-library/jest-dom/vitest";

import { CautionBanners } from "./CautionBanners";

describe("CautionBanners component", () => {
  it("renders nothing when no caution conditions exist", () => {
    const { container } = render(<CautionBanners />);

    expect(container.firstChild).toBeNull();
  });

  it("shows a warning when score difference exceeds 20", () => {
    render(<CautionBanners scoreDifference={25} />);

    expect(
      screen.getByText("Significant score difference")
    ).toBeInTheDocument();

    expect(
      screen.getByText(/difference of 25 points/)
    ).toBeInTheDocument();
  });

  it("shows a warning when fallback scoring was used", () => {
    render(<CautionBanners fallbackUsed />);

    expect(
      screen.getByText("Fallback scoring was used")
    ).toBeInTheDocument();
  });

  it("shows a warning when evidence is insufficient", () => {
    render(<CautionBanners insufficientEvidence />);

    expect(
      screen.getByText("Insufficient evidence")
    ).toBeInTheDocument();
  });

  it("shows multiple warnings when multiple conditions exist", () => {
    render(
      <CautionBanners
        scoreDifference={30}
        fallbackUsed
        insufficientEvidence
      />
    );

    expect(
      screen.getByText("Significant score difference")
    ).toBeInTheDocument();

    expect(
      screen.getByText("Fallback scoring was used")
    ).toBeInTheDocument();

    expect(
      screen.getByText("Insufficient evidence")
    ).toBeInTheDocument();
  });
});
