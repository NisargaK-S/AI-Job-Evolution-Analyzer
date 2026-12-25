
"use client";

import { useAnalysis } from "@/context/AnalysisContext";
import { TaskSection } from "@/components/tasks/TaskSection";
import type { TaskDetail } from "@/components/tasks/TaskDetailDrawer";
import { EvidencePanel } from "@/components/evidence/EvidencePanel";
import { CautionBanners } from "@/components/banners/CautionBanners";
import { Navbar } from "@/components/layout/Navbar";



const validCategories = [
  "Highly Automatable",
  "AI-augmented",
  "Human-dependent",
] as const;

function Section({
  title,
  children,
}: {
  title: string;
  children: React.ReactNode;
}) {
  return (
    <section className="rounded-xl border border-gray-200 bg-white p-6 shadow-sm">
      <h2 className="mb-4 text-xl font-semibold text-gray-900">
        {title}
      </h2>
      {children}
    </section>
  );
}

function getExposureBand(band: string | null) {
  switch (band?.toLowerCase()) {
    case "low":
      return "Lower exposure band relative to other occupations";
    case "moderate":
      return "Middle exposure band relative to other occupations";
    case "high":
      return "Upper exposure band relative to other occupations";
    default:
      return "No comparison band available";
  }
}

export default function ResultsPage() {
  const { analysisResult, isHydrated } = useAnalysis();

  if (!isHydrated) {
    return <main className="p-10">Loading results...</main>;
  }

  if (!analysisResult) {
    return (
      <main className="p-10">
        <h1 className="text-2xl font-bold">No analysis results found</h1>
        <a href="/analyze" className="mt-4 inline-block text-blue-600 hover:underline">
          Analyze a job
        </a>
      </main>
    );
  }

  const data = analysisResult;
  const taskDetails: TaskDetail[] = data.tasks
  .filter(
    (task) =>
      typeof task.exposureScore === "number" &&
      validCategories.includes(
        task.classification as (typeof validCategories)[number]
      )
  )
  .map((task) => ({
    id: task.id,
    name: task.text,
    explanation: task.rationale,
    importance: task.importance ?? null,
    score: task.exposureScore!,
    category: task.classification as TaskDetail["category"],
    source: task.provenance ?? null,
  }));

const unscoredTasks = data.tasks.filter(
  (task) =>
    typeof task.exposureScore !== "number" ||
    !validCategories.includes(
      task.classification as (typeof validCategories)[number]
    )
);
  const { occupation, overall, skillGap } = data;

  // Evidence data mapped to the EvidencePanel interface.
  const getEvidenceNumber = (
  source: Record<string, unknown>,
  key: string
): number | null => {
  const value = source[key];

  return typeof value === "number" && Number.isFinite(value)
    ? value
    : null;
};

const getEvidenceBoolean = (
  source: Record<string, unknown>,
  key: string
): boolean | null => {
  const value = source[key];

  return typeof value === "boolean" ? value : null;
};

const getEvidenceString = (
  source: Record<string, unknown>,
  key: string
): string | null => {
  const value = source[key];

  return typeof value === "string" ? value : null;
};

const evidenceData = {
  officialSources: getEvidenceNumber(
    data.evidence.taskProvenance,
    "officialOnetTasks"
  ),
  supplementarySources: getEvidenceNumber(
    data.evidence.taskProvenance,
    "aiSupplementaryTasks"
  ),
  tasksWithImportance: data.tasks.filter(
    (task) => typeof task.importance === "number"
  ).length,
  ragRetrieved: getEvidenceNumber(
    data.evidence.ragUsage,
    "ragDocsRetrieved"
  ),
  ragUsedForSupplementation: getEvidenceBoolean(
    data.evidence.ragUsage,
    "ragUsedForSupplementation"
  ),
  ragUsedForClassification: getEvidenceBoolean(
    data.evidence.ragUsage,
    "ragUsedForClassification"
  ),
  scoringMode: getEvidenceString(
    data.evidence.onetRatingCoverage,
    "weightingBasis"
  ),
};

  const fallbackUsed =
    overall.source === "engine_fallback" ||
    data.warnings.some((warning) =>
      ["HEURISTIC_SCORING", "MODEL_FALLBACK"].includes(warning.code)
    );

  const insufficientEvidence = data.tasks.some(
    (task) =>
      task.exposureScore === null ||
      task.classification === "Insufficient evidence"
  );

  return (
    <main className="min-h-screen bg-gray-50 px-4 py-10 sm:px-6">
      <Navbar />
      <div className="mx-auto max-w-6xl space-y-8">

        {/* Header */}
        <header>
          <p className="text-sm font-medium text-blue-600">
            AI JOB EVOLUTION ANALYZER
          </p>

          <h1 className="mt-2 text-3xl font-bold text-gray-900">
            Job Evolution Analysis
          </h1>

          <p className="mt-2 text-gray-600">
            Understand how technology may affect this occupation.
          </p>
        </header>

        {/* Occupation Match */}
        {occupation.needsConfirmation && (
          <div className="rounded-xl border border-amber-300 bg-amber-50 p-5">
            <h2 className="font-semibold text-amber-900">
              Confirm your occupation
            </h2>

            <p className="mt-2 text-sm text-amber-800">
              Your title <strong>{occupation.inputTitle}</strong> matched{" "}
              <strong>{occupation.onetTitle}</strong>. This match may not
              represent your exact role.
            </p>

            <div className="mt-3 space-y-2">
              {occupation.candidates.map((candidate) => (
                <div
                  key={candidate.onetCode}
                  className="rounded-lg bg-white p-3 text-sm"
                >
                  <p className="font-medium text-gray-900">
                    {candidate.onetTitle}
                  </p>

                  <p className="text-gray-500">
                    Match score:{" "}
                    {(
                      (candidate.similarityScore ?? 0) * 100
                    ).toFixed(1)}
                    %
                  </p>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Overall Exposure Score */}
        <Section title="Overall Exposure Score">
          <div className="flex flex-col gap-4 sm:flex-row sm:items-center">
            <div>
              <p className="text-5xl font-bold text-blue-600">
                {overall.score ?? "N/A"}
                {overall.score !== null && (
                  <span className="text-2xl">/100</span>
                )}
              </p>

              <p className="mt-2 text-gray-600">
                {getExposureBand(overall.band ?? null)}
              </p>
            </div>

            <div className="sm:ml-auto">
              <span className="rounded-full bg-blue-100 px-4 py-2 text-sm font-medium text-blue-800">
                Source: {overall.source}
              </span>
            </div>
          </div>

          <p className="mt-4 text-sm text-gray-500">
            This score estimates occupational exposure to technology.
            It does not predict job loss.
          </p>
        </Section>

        {/* Important Notes */}
        {data.warnings.length > 0 && (
          <Section title="Important Notes">
            <div className="space-y-3">
              {data.warnings.map((warning, index) => (
                <div
                  key={`${warning.code}-${index}`}
                  className="rounded-lg bg-amber-50 p-4"
                >
                  <p className="font-medium text-amber-900">
                    {warning.code.replaceAll("_", " ")}
                  </p>

                  <p className="mt-1 text-sm text-amber-800">
                    {warning.message}
                  </p>
                </div>
              ))}
            </div>
          </Section>
        )}

        {/* Caution Banners */}
        <CautionBanners
          fallbackUsed={fallbackUsed}
          insufficientEvidence={insufficientEvidence}
        />

        {/* Evidence Panel */}
        <EvidencePanel evidence={evidenceData} />

        {/* Task Analysis */}
        <TaskSection tasks={taskDetails} />

        {unscoredTasks.length > 0 && (
          <Section title="Tasks Without Reliable Scores">
            <p className="mb-3 text-sm text-gray-600">
              These tasks do not have a usable exposure score and are
              excluded from the task charts.
            </p>

            {unscoredTasks.map((task) => (
              <p
                key={task.id}
                className="border-t py-3 text-sm text-gray-700"
              >
                {task.text} — {task.classification}
              </p>
            ))}
          </Section>
        )}

        {/* Skills Gap */}
        <Section title="Skills Gap Analysis">
          {!skillGap.userSkillsProvided ? (
            <p className="text-gray-600">
              No skills were provided. Add your skills to get a
              personalized skills gap analysis.
            </p>
          ) : (
            <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
              {(
                [
                  ["Have", skillGap.have, "bg-green-100 text-green-800"],
                  ["Partial", skillGap.partial, "bg-yellow-100 text-yellow-800"],
                  ["Missing", skillGap.missing, "bg-red-100 text-red-800"],
                  ["Not Provided", skillGap.notProvided, "bg-gray-100 text-gray-700"],
                ] as const
              ).map(([title, skills, style]) => (
                <div key={title} className="rounded-lg border p-4">
                  <div className="mb-3 flex items-center justify-between gap-2">
                    <h3 className="font-semibold text-gray-900">
                      {title}
                    </h3>

                    <span className={`rounded-full px-2 py-1 text-xs ${style}`}>
                      {skills.length}
                    </span>
                  </div>

                  {skills.length === 0 ? (
                    <p className="text-sm text-gray-400">None</p>
                  ) : (
                    <ul className="space-y-2">
                      {skills.map((skill) => (
                        <li
                          key={skill.skill}
                          className="text-sm text-gray-700"
                        >
                          {skill.skill}
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              ))}
            </div>
          )}
        </Section>

        {/* Related Careers */}
        <Section title="Related Career Paths">
          <div className="grid gap-4 sm:grid-cols-2">
            {data.relatedCareers.map((career) => (
              <div
                key={career.onetCode ?? career.title}
                className="rounded-lg border p-4"
              >
                <h3 className="font-medium text-gray-900">
                  {career.title}
                </h3>

                <p className="mt-1 text-sm text-gray-500">
                  Similarity:{" "}
                  {career.similarity !== null &&
                  career.similarity !== undefined
                    ? `${(career.similarity * 100).toFixed(1)}%`
                    : "N/A"}
                </p>

                {career.reason && (
                  <p className="mt-2 text-sm text-gray-600">
                    {career.reason}
                  </p>
                )}
              </div>
            ))}
          </div>
        </Section>

        {/* Learning Resources */}
        <Section title="Recommended Learning Resources">
          <div className="space-y-4">
            {data.learningResources.map((resource, index) => (
              <div
                key={`${resource.skill}-${resource.provider}-${index}`}
                className="rounded-lg border p-4"
              >
                <p className="text-sm text-blue-600">
                  {resource.skill}
                </p>

                <h3 className="mt-1 font-semibold text-gray-900">
                  {resource.title}
                </h3>

                <p className="mt-1 text-sm text-gray-600">
                  {resource.description}
                </p>

                <p className="mt-1 text-xs text-gray-500">
                  {resource.provider} ·{" "}
                  {resource.verified ? "Verified" : "Search link"}
                </p>

                <a
                  href={resource.url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="mt-3 inline-block text-sm font-medium text-blue-600 hover:underline"
                >
                  Explore resource →
                </a>
              </div>
            ))}
          </div>
        </Section>

        {/* Disclaimer */}
        <footer className="rounded-xl bg-gray-100 p-5 text-sm text-gray-600">
          <p className="font-semibold text-gray-800">
            Disclaimer
          </p>

          <p className="mt-2">{data.disclaimer}</p>
        </footer>

      </div>
    </main>
  );
}
