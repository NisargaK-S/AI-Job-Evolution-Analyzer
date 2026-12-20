
export interface AnalysisResponse {
  occupation: {
    status: string;
    needsConfirmation: boolean;
    inputTitle: string;
    onetCode: string | null;
    onetTitle: string | null;
    matchScore: number | null;
    candidates: {
      onetCode: string;
      onetTitle: string;
      matchedAlias?: string | null;
      similarityScore?: number | null;
      matchType?: string | null;
      explanation?: string | null;
    }[];
  };

  overall: {
    score: number | null;
    source: string;
    band: string | null;
  };

  engineScore: number | null;
  modelScore?: number | null;

  tasks: {
  id: string;
  text: string;
  importance?: number | null;
  relevance?: number | null;
  frequency?: number | null;
  priority?: number | null;
  ratings: {
    toolCoverage?: number | null;
    trendMomentum?: number | null;
    judgmentReliance?: number | null;
  };
  ratingsSource?: string | null;
  provenance?: string | null;
  rationale?: string | null;
  signalStatus?: string | null;
  evidenceDimensions?: string | null;
  classificationProvenance?: string | null;
  automationPotential?: number | null;
  humanDependency?: number | null;
  exposureScore?: number | null;
  classification: string;
  includedInAggregate: boolean;
  scoreStatus?: string | null;
  rank?: number | null;
}[];

  skillGap: {
    userSkillsProvided: boolean;
    have: Skill[];
    partial: Skill[];
    missing: Skill[];
    notProvided: Skill[];
  };

  relatedCareers: {
    title: string;
    onetCode?: string | null;
    similarity?: number | null;
    reason?: string | null;
  }[];

  learningResources: {
    skill: string;
    title: string;
    url: string;
    status?: string | null;
    whyItMatters?: string | null;
    mode?: string | null;
    provider?: string | null;
    description?: string | null;
    verified?: boolean;
  }[];

  evidence: {
    signalMode?: string | null;
    taskSource?: string | null;
    ratingsSource?: string | null;
    scoreComposition?: string | null;
    officialOnlyScore?: number | null;
    blendedScore?: number | null;
    tasksAnalyzed?: number | null;
    ragDocsUsed?: number | null;
    taskCoverage?: Record<string, unknown>;
    classificationCoverage?: Record<string, unknown>;
    onetRatingCoverage?: Record<string, unknown>;
    taskProvenance?: Record<string, unknown>;
    ragUsage?: Record<string, unknown>;
    timingsS?: Record<string, unknown>;
  };

  warnings: {
    code: string;
    severity: string;
    message: string;
  }[];

  disclaimer?: string;
}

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
