
import type { AnalysisInput } from "@/context/AnalysisContext";
import type { components } from "./api-types";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL;
const REQUEST_TIMEOUT = 30_000;

export type ApiErrorType =
  | "configuration"
  | "network"
  | "timeout"
  | "no-match"
  | "server"
  | "rate-limited"
  | "http";

export class ApiError extends Error {
  type: ApiErrorType;
  status?: number;
  retryAfter?: string;

  constructor(
    message: string,
    type: ApiErrorType,
    status?: number,
    retryAfter?: string
  ) {
    super(message);
    this.name = "ApiError";
    this.type = type;
    this.status = status;
    this.retryAfter = retryAfter;
  }
}

export async function apiRequest<T>(
  endpoint: string,
  options: RequestInit = {}
): Promise<T> {
  if (!API_BASE_URL) {
    throw new ApiError(
      "API base URL is not configured.",
      "configuration"
    );
  }

  const controller = new AbortController();

  const timeoutId = setTimeout(
    () => controller.abort(),
    REQUEST_TIMEOUT
  );

  try {
    const response = await fetch(
      `${API_BASE_URL}${endpoint}`,
      {
        ...options,
        signal: controller.signal,
        headers: {
          "Content-Type": "application/json",
          ...options.headers,
        },
      }
    );

    if (!response.ok) {
      const message =
        (await response.text()) ||
        `Request failed with status ${response.status}`;

      if (response.status === 429) {
        throw new ApiError(
          message,
          "rate-limited",
          429,
          response.headers.get("Retry-After") ?? undefined
        );
      }

      if (response.status === 404) {
        throw new ApiError(message, "no-match", 404);
      }

      if (response.status >= 500) {
        throw new ApiError(message, "server", response.status);
      }

      throw new ApiError(message, "http", response.status);
    }

    return (await response.json()) as T;
  } catch (error) {
    if (error instanceof ApiError) {
      throw error;
    }

    if (error instanceof Error && error.name === "AbortError") {
      throw new ApiError(
        "The request timed out. Please try again.",
        "timeout"
      );
    }

    throw new ApiError(
      "Unable to connect to the server. Please check your connection.",
      "network"
    );
  } finally {
    clearTimeout(timeoutId);
  }
}

export async function analyzeJob<TResponse>(
  input: AnalysisInput,
  endpoint: string
): Promise<TResponse> {
  return apiRequest<TResponse>(endpoint, {
    method: "POST",
    body: JSON.stringify(input),
  });
}

export type MatchRequest = components["schemas"]["MatchRequest"];
export type MatchResponse = components["schemas"]["MatchResponse"];

export type AnalyzeRequest = components["schemas"]["AnalyzeRequest"];
export type AnalyzeResponse = components["schemas"]["AnalyzeResponse"];

export async function matchOccupation(
  input: MatchRequest
): Promise<MatchResponse> {
  return apiRequest<MatchResponse>("/v1/match", {
    method: "POST",
    body: JSON.stringify(input),
  });
}

export async function analyzeJobWithBackend(
  input: AnalyzeRequest
): Promise<AnalyzeResponse> {
  return apiRequest<AnalyzeResponse>("/v1/analyze", {
    method: "POST",
    body: JSON.stringify(input),
  });
}
