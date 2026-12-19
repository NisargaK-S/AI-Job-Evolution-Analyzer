import { setupServer } from "msw/node";

// MSW server for intercepting API requests during tests.
export const server = setupServer();