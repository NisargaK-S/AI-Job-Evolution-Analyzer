
"use client";

import Link from "next/link";

import { useAnalysis } from "@/context/AnalysisContext";
import { Navbar } from "@/components/layout/Navbar";
import { Footer } from "@/components/layout/Footer";
import { TaskSection } from "@/components/tasks/TaskSection";
import type { TaskDetail } from "@/components/tasks/TaskDetailDrawer";
import { EvidencePanel } from "@/components/evidence/EvidencePanel";
import { CautionBanners } from "@/components/banners/CautionBanners";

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
    <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm dark:border-slate-800 dark:bg-slate-900">
      <h2 className="mb-4 text-xl font-semibold text-slate-900 dark:text-slate-100">
        {title}
      </h2>
      {children}
    </section>
  );
}

function getExposureBand(band: string | null | undefined) {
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
  const { analysisResult, analysisInput, isHydrated } = useAnalysis();

  if (!isHydrated) {
    return (
      <>
        <Navbar />
        <main className="flex min-h-[60vh] items-center justify-center bg-slate-50 dark:bg-slate-950">
          <p className="text-slate-600 dark:text-slate-300">
            Loading your analysis...
          </p>
        </main>
        <Footer />
      </>
    );
  }

  if (!analysisResult) {
    return (
      <>
        <Navbar />
        <main className="flex min-h-[60vh] items-center justify-center bg-slate-50 px-6 dark:bg-slate-950">
          <div className="max-w-lg rounded-xl border border-slate-200 bg-white p-8 text-center shadow-sm dark:border-slate-800 dark:bg-slate-900">
            <h1 className="text-2xl font-bold text-slate-900 dark:text-slate-100">
              No analysis available
            </h1>

            <p className="mt-3 text-slate-600 dark:text-slate-400">
              Please submit your job details to generate an analysis.
            </p>

            <Link
              href="/analyze"
              className="mt-6 inline-block rounded-lg bg-blue-600 px-6 py-3 font-semibold text-white transition hover:bg-blue-700"
            >
              Analyze a Job
            </Link>
          </div>
        </main>
        <Footer />
      </>
    );
  }

  const data = analysisResult;
  const { occupation, overall, skillGap } = data;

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
      explanation: task.rationale ?? undefined,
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

  const evidenceData = {
    officialSources: null,
    supplementarySources: null,
    tasksWithImportance: data.tasks.filter(
      (task) => typeof task.importance === "number"
    ).length,
    ragRetrieved: null,
    ragUsed: data.evidence.ragDocsUsed ?? null,
    scoringMode: data.evidence.signalMode ?? null,
  };

  const fallbackUsed =
    overall.source === "engine_fallback" ||
    data.warnings.some((warning) =>
      ["HEURISTIC_SCORING", "MODEL_FALLBACK"].includes(warning.code)
    );

  const insufficientEvidence =
    data.warnings.some(
      (warning) => warning.code === "INSUFFICIENT_INPUT"
    ) ||
    data.tasks.some(
      (task) =>
        task.exposureScore === null ||
        task.classification === "Insufficient evidence"
    );

  const scoreDifference =
    typeof data.modelScore === "number" &&
    typeof data.engineScore === "number"
      ? Math.abs(data.modelScore - data.engineScore)
      : null;

  const hasModelScore =
    overall.score !== null && overall.score !== undefined;

  const jobTitle =
    analysisInput?.jobTitle || occupation.inputTitle;

  return (
    <>
      <Navbar />

      <main className="min-h-screen bg-slate-50 px-4 py-10 dark:bg-slate-950 sm:px-6">
        <div className="mx-auto max-w-6xl space-y-8">

          {/* Header */}
          <header>
            <p className="text-sm font-medium text-blue-600">
              AI JOB EVOLUTION ANALYZER
            </p>

            <h1 className="mt-2 text-3xl font-bold text-slate-900 dark:text-slate-100">
              Job Evolution Analysis
            </h1>

            <p className="mt-2 text-slate-600 dark:text-slate-400">
              Understand how technology may affect this occupation.
            </p>

            <p className="mt-3 text-sm text-slate-500 dark:text-slate-400">
              Job title: <strong>{jobTitle}</strong>
            </p>

            {occupation.onetTitle && (
              <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
                Matched occupation: <strong>{occupation.onetTitle}</strong>
              </p>
            )}
          </header>

          {/* Occupation Match */}
          {occupation.needsConfirmation && (
            <Section title="Occupation Match">
              <div className="rounded-lg border border-amber-200 bg-amber-50 p-4 dark:border-amber-900 dark:bg-amber-950">
                <h3 className="font-semibold text-amber-900 dark:text-amber-200">
                  Occupation match requires attention
                </h3>

                <p className="mt-2 text-sm text-amber-800 dark:text-amber-300">
                  Your entered title, {occupation.inputTitle}, may have
                  multiple possible occupation matches.
                </p>

                <div className="mt-4 space-y-3">
                  {occupation.candidates.map((candidate) => (
                    <div
                      key={candidate.onetCode}
                      className="rounded-lg bg-white p-4 dark:bg-slate-900"
                    >
                      <p className="font-medium text-slate-900 dark:text-slate-100">
                        {candidate.onetTitle}
                      </p>

                      <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
                        O*NET Code: {candidate.onetCode}
                      </p>

                      {candidate.explanation && (
                        <p className="mt-2 text-sm text-slate-600 dark:text-slate-300">
                          {candidate.explanation}
                        </p>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            </Section>
          )}

          {/* Overall Model Score */}
          <Section title="Overall AI Exposure Score">
            <div className="flex flex-col gap-4 sm:flex-row sm:items-center">
              <div>
                {hasModelScore ? (
                  <>
                    <p className="text-5xl font-bold text-blue-600">
                      {overall.score!.toFixed(1)}
                      <span className="text-2xl">/100</span>
                    </p>

                    <p className="mt-2 text-slate-600 dark:text-slate-400">
                      {getExposureBand(overall.band)}
                    </p>

                    {typeof data.modelTypicalError === "number" && (
                      <p className="mt-2 text-sm text-slate-500 dark:text-slate-400">
                        Typical model error: approximately ±
                        {data.modelTypicalError.toFixed(1)} points.
                      </p>
                    )}
                  </>
                ) : (
                  <>
                    <p className="text-2xl font-bold text-amber-600">
                      Not enough information
                    </p>

                    <p className="mt-2 text-sm text-slate-600 dark:text-slate-400">
                      Add a more detailed job description to generate
                      an overall model score.
                    </p>
                  </>
                )}
              </div>

              <div className="sm:ml-auto">
                <span className="rounded-full bg-blue-100 px-4 py-2 text-sm font-medium text-blue-800 dark:bg-blue-950 dark:text-blue-300">
                  Source: {overall.source}
                </span>
              </div>
            </div>

            {typeof data.engineScore === "number" && (
              <div className="mt-6 rounded-lg bg-slate-100 p-4 dark:bg-slate-800">
                <p className="font-semibold text-slate-900 dark:text-slate-100">
                  Task-level engine score
                </p>

                <p className="mt-1 text-2xl font-bold text-slate-700 dark:text-slate-200">
                  {data.engineScore.toFixed(1)}/100
                </p>

                <p className="mt-2 text-sm text-slate-600 dark:text-slate-400">
                  This score is based on task-level analysis. It is
                  separate from the overall model score.
                </p>
              </div>
            )}

            <p className="mt-4 text-sm text-slate-500 dark:text-slate-400">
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
                    className="rounded-lg bg-amber-50 p-4 dark:bg-amber-950"
                  >
                    <p className="font-medium text-amber-900 dark:text-amber-200">
                      {warning.code.replaceAll("_", " ")}
                    </p>

                    <p className="mt-1 text-sm text-amber-800 dark:text-amber-300">
                      {warning.message}
                    </p>
                  </div>
                ))}
              </div>
            </Section>
          )}

          {/* Caution Banners */}
          <CautionBanners
            scoreDifference={scoreDifference}
            fallbackUsed={fallbackUsed}
            insufficientEvidence={insufficientEvidence}
          />

          {/* Evidence Panel */}
          <EvidencePanel evidence={evidenceData} />

          {/* Task Analysis */}
          {taskDetails.length > 0 ? (
            <TaskSection tasks={taskDetails} />
          ) : (
            <Section title="Task Analysis">
              <p className="text-slate-600 dark:text-slate-400">
                No tasks with reliable exposure scores are available
                for this analysis.
              </p>
            </Section>
          )}

          {/* Unscored Tasks */}
          {unscoredTasks.length > 0 && (
            <Section title="Tasks Without Reliable Scores">
              <p className="mb-3 text-sm text-slate-600 dark:text-slate-400">
                These tasks do not have a usable exposure score and
                are excluded from the task charts.
              </p>

              <div className="space-y-3">
                {unscoredTasks.map((task) => (
                  <div
                    key={task.id}
                    className="border-t border-slate-200 py-3 text-sm dark:border-slate-700"
                  >
                    <p className="font-medium text-slate-800 dark:text-slate-200">
                      {task.text}
                    </p>

                    <p className="mt-1 text-slate-500 dark:text-slate-400">
                      {task.classification}
                    </p>
                  </div>
                ))}
              </div>
            </Section>
          )}

          {/* Skills Gap */}
          <Section title="Skills Gap Analysis">
            {!skillGap.userSkillsProvided ? (
              <p className="text-slate-600 dark:text-slate-400">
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
                    ["Not Provided", skillGap.notProvided, "bg-slate-100 text-slate-700"],
                  ] as const
                ).map(([title, skills, style]) => (
                  <div
                    key={title}
                    className="rounded-lg border border-slate-200 p-4 dark:border-slate-700"
                  >
                    <div className="mb-3 flex items-center justify-between gap-2">
                      <h3 className="font-semibold text-slate-900 dark:text-slate-100">
                        {title}
                      </h3>

                      <span className={`rounded-full px-2 py-1 text-xs ${style}`}>
                        {skills.length}
                      </span>
                    </div>

                    {skills.length === 0 ? (
                      <p className="text-sm text-slate-400">None</p>
                    ) : (
                      <ul className="space-y-2">
                        {skills.map((skill) => (
                          <li
                            key={skill.skill}
                            className="text-sm text-slate-700 dark:text-slate-300"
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
            {data.relatedCareers.length === 0 ? (
              <p className="text-sm text-slate-500 dark:text-slate-400">
                No related career paths are available.
              </p>
            ) : (
              <div className="grid gap-4 sm:grid-cols-2">
                {data.relatedCareers.map((career) => (
                  <div
                    key={career.onetCode ?? career.title}
                    className="rounded-lg border border-slate-200 p-4 dark:border-slate-700"
                  >
                    <h3 className="font-medium text-slate-900 dark:text-slate-100">
                      {career.title}
                    </h3>

                    {career.onetCode && (
                      <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
                        O*NET Code: {career.onetCode}
                      </p>
                    )}

                    <p className="mt-2 text-sm text-slate-600 dark:text-slate-400">
                      Similarity:{" "}
                      {career.similarity !== null &&
                      career.similarity !== undefined
                        ? `${(career.similarity * 100).toFixed(1)}%`
                        : "N/A"}
                    </p>

                    {career.reason && (
                      <p className="mt-2 text-sm text-slate-600 dark:text-slate-400">
                        {career.reason}
                      </p>
                    )}
                  </div>
                ))}
              </div>
            )}
          </Section>

          {/* Learning Resources */}
          <Section title="Recommended Learning Resources">
            {data.learningResources.length === 0 ? (
              <p className="text-sm text-slate-500 dark:text-slate-400">
                No learning resources are available for this analysis.
              </p>
            ) : (
              <div className="space-y-4">
                {data.learningResources.map((resource, index) => (
                  <div
                    key={`${resource.skill}-${resource.title}-${index}`}
                    className="rounded-lg border border-slate-200 p-4 dark:border-slate-700"
                  >
                    <p className="text-sm text-blue-600">
                      {resource.skill}
                    </p>

                    <h3 className="mt-1 font-semibold text-slate-900 dark:text-slate-100">
                      {resource.title}
                    </h3>

                    {resource.description && (
                      <p className="mt-1 text-sm text-slate-600 dark:text-slate-400">
                        {resource.description}
                      </p>
                    )}

                    {resource.provider && (
                      <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
                        {resource.provider}
                      </p>
                    )}

                    <a
                      href={resource.url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="mt-3 inline-block text-sm font-medium text-blue-600 hover:underline"
                    >
                      Explore resource
                    </a>
                  </div>
                ))}
              </div>
            )}
          </Section>

          {/* Disclaimer */}
          <footer className="rounded-xl bg-slate-100 p-5 text-sm text-slate-600 dark:bg-slate-900 dark:text-slate-400">
            <p className="font-semibold text-slate-800 dark:text-slate-200">
              Disclaimer
            </p>

            <p className="mt-2">{data.disclaimer}</p>
          </footer>

          <div className="flex flex-wrap gap-3">
            <Link
              href="/analyze"
              className="rounded-lg bg-blue-600 px-5 py-3 text-sm font-semibold text-white transition hover:bg-blue-700"
            >
              Analyze Another Job
            </Link>
          </div>
        </div>
      </main>

      <Footer />
    </>
  );
}
