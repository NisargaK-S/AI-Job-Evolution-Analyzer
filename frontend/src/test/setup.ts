import "@testing-library/jest-dom/vitest";
import { afterAll, afterEach, beforeAll } from "vitest";
import { server } from "./mswServer";

// Start the mock server before tests.
beforeAll(() => {
  server.listen();
});

// Reset handlers after each test.
afterEach(() => {
  server.resetHandlers();
});

// Stop the mock server after all tests.
afterAll(() => {
  server.close();
});