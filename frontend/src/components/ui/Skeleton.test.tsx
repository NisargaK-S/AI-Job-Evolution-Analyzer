
import { describe, it, expect } from "vitest";
import { render } from "@testing-library/react";
import "@testing-library/jest-dom/vitest";

import { Skeleton } from "./Skeleton";

describe("Skeleton component", () => {
  it("renders one placeholder line by default", () => {
    const { container } = render(<Skeleton />);

    const placeholders = container.querySelectorAll(".animate-pulse > div");

    expect(placeholders).toHaveLength(1);
  });

  it("renders the requested number of placeholder lines", () => {
    const { container } = render(<Skeleton lines={4} />);

    const placeholders = container.querySelectorAll(".animate-pulse > div");

    expect(placeholders).toHaveLength(4);
  });

  it("renders at least one line when lines is zero", () => {
    const { container } = render(<Skeleton lines={0} />);

    const placeholders = container.querySelectorAll(".animate-pulse > div");

    expect(placeholders).toHaveLength(1);
  });

  it("accepts a custom className", () => {
  const { container } = render(
    <Skeleton className="custom-skeleton" />
  );

  expect(container.firstChild).toHaveClass("custom-skeleton");
});
});
