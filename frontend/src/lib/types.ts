import type { AnalyzeResponse } from "@/lib/api";

export type AnalysisResponse = AnalyzeResponse;
export interface Skill {
  skill: string;
  category?: string | null;
  priority?: string | null;
  source?: string | null;
  bestUserMatch?: string | null;
  similarity?: number | null;
  status: string;
  reason?: string | null;
}
