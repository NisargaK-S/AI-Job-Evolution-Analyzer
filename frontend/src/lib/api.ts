
import type { AnalysisInput } from "@/context/AnalysisContext";
import type { components, operations } from "@/lib/api-types";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL;
const REQUEST_TIMEOUT = 200_000;

// API response and request types
export type HealthResponse =
  operations["health_v1_health_get"]["responses"][200]["content"]["application/json"];

export type MatchRequest = components["schemas"]["MatchRequest"];
export type MatchResponse =
  operations["match_v1_match_post"]["responses"][200]["content"]["application/json"];

export type TitlesResponse =
  operations["titles_v1_titles_get"]["responses"][200]["content"]["application/json"];

export type AnalyzeRequest = components["schemas"]["AnalyzeRequest"];
export type AnalyzeResponse =
  operations["analyze_v1_analyze_post"]["responses"][200]["content"]["application/json"];

export type ApiErrorType =
  | "configuration"
  | "network"
  | "timeout"
  | "no-match"
  | "rate-limit"
  | "rate-limited"
  | "server"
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

// Common API request handler
export async function apiRequest<T>(
  endpoint: string,
  options: RequestInit = {},
  timeout = REQUEST_TIMEOUT
): Promise<T> {
  if (!API_BASE_URL) {
    throw new ApiError("API base URL is not configured.", "configuration");
  }

  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), timeout);

  try {
    const response = await fetch(`${API_BASE_URL}${endpoint}`, {
      ...options,
      signal: controller.signal,
      headers: {
        "Content-Type": "application/json",
        ...options.headers,
      },
    });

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
        "The request took too long. Please try again.",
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

// Check backend health
export async function getHealth(): Promise<HealthResponse> {
  return apiRequest<HealthResponse>("/v1/health", {}, 10_000);
}

// Match entered job title to an occupation
export async function matchOccupation(
  input: MatchRequest
): Promise<MatchResponse> {
  return apiRequest<MatchResponse>("/v1/match", {
    method: "POST",
    body: JSON.stringify(input),
  });
}

// Get job-title suggestions
export async function getTitles(q: string): Promise<TitlesResponse> {
  return apiRequest<TitlesResponse>(
    `/v1/titles?q=${encodeURIComponent(q)}`,
    {},
    10_000
  );
}

// Analyze the confirmed occupation
export async function analyzeOccupation(
  input: AnalyzeRequest
): Promise<AnalyzeResponse> {
  return apiRequest<AnalyzeResponse>("/v1/analyze", {
    method: "POST",
    body: JSON.stringify(input),
  });
}

// Compatibility function used by JobForm
export async function analyzeJobWithBackend(
  input: AnalyzeRequest
): Promise<AnalyzeResponse> {
  return analyzeOccupation(input);
}

// Convert form input into the backend request format
export function createAnalyzeRequest(
  input: AnalysisInput,
  confirmedOnetCode?: string,
  confirmedOnetTitle?: string
): AnalyzeRequest {
  return {
    jobTitle: input.jobTitle,
    description: input.description ?? "",
    skills: input.skills ?? [],
    confirmedOnetCode,
    confirmedOnetTitle,
    forceCustom: false,
  };
}
