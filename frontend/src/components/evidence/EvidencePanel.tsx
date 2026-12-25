
export interface EvidenceData {
  officialSources?: number | null;
  supplementarySources?: number | null;
  tasksWithImportance?: number | null;
  ragRetrieved?: number | null;
  ragUsedForSupplementation?: boolean | null;
  ragUsedForClassification?: boolean | null;
  scoringMode?: string | null;
}

type EvidencePanelProps = {
  evidence: EvidenceData;
  title?: string;
};

function toCount(value: number | null | undefined): number | null {
  if (typeof value !== "number" || !Number.isFinite(value) || value < 0) {
    return null;
  }

  return Math.floor(value);
}

function formatCount(value: number | null): string {
  return value === null ? "Not available" : String(value);
}

function formatStatus(value: boolean | null | undefined): string {
  return typeof value === "boolean"
    ? value ? "Yes" : "No"
    : "Not available";
}

type StatCardProps = {
  label: string;
  value: string;
  note?: string;
  isMissing?: boolean;
};

function StatCard({
  label,
  value,
  note,
  isMissing = false,
}: StatCardProps) {
  return (
    <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 dark:border-slate-700 dark:bg-slate-800">
      <dt className="text-sm font-semibold text-slate-700 dark:text-slate-300">
        {label}
      </dt>

      <dd
        className={`mt-2 break-words font-bold ${
          isMissing
            ? "text-base text-slate-600 dark:text-slate-400"
            : "text-2xl text-slate-900 dark:text-slate-100"
        }`}
      >
        {value}
      </dd>

      {note && (
        <p className="mt-1 text-xs leading-5 text-slate-600 dark:text-slate-400">
          {note}
        </p>
      )}
    </div>
  );
}

export function EvidencePanel({
  evidence,
  title = "Evidence and Coverage",
}: EvidencePanelProps) {
  const official = toCount(evidence.officialSources);
  const supplementary = toCount(evidence.supplementarySources);
  const withImportance = toCount(evidence.tasksWithImportance);
  const retrieved = toCount(evidence.ragRetrieved);
  const scoringMode = evidence.scoringMode?.trim();

  const noEvidenceAtAll = official === 0 && supplementary === 0;

  return (
    <section
      aria-labelledby="evidence-panel-heading"
      className="rounded-2xl border border-slate-200 bg-white p-4 text-slate-900 shadow-sm dark:border-slate-800 dark:bg-slate-900 dark:text-slate-100 md:p-6"
    >
      <h2
        id="evidence-panel-heading"
        className="text-xl font-bold tracking-tight"
      >
        {title}
      </h2>

      <p className="mt-1 text-sm text-slate-600 dark:text-slate-300">
        This shows how much evidence supports the analysis and where it came
        from.
      </p>

      {noEvidenceAtAll && (
        <p
          role="status"
          className="mt-4 rounded-lg border border-amber-200 bg-amber-50 p-3 text-sm text-amber-900 dark:border-amber-900 dark:bg-amber-950 dark:text-amber-200"
        >
          No official or supplementary sources were reported, so treat these
          results with extra caution.
        </p>
      )}

      <dl className="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        <StatCard
          label="Official sources"
          value={formatCount(official)}
          note="Tasks from the official O*NET database."
          isMissing={official === null}
        />

        <StatCard
          label="Supplementary sources"
          value={formatCount(supplementary)}
          note="Additional tasks outside the official database."
          isMissing={supplementary === null}
        />

        <StatCard
          label="Tasks with importance ratings"
          value={formatCount(withImportance)}
          note={
            withImportance === 0
              ? "No tasks have importance ratings."
              : undefined
          }
          isMissing={withImportance === null}
        />

        <StatCard
  label="RAG documents retrieved"
  value={formatCount(retrieved)}
  note={
    retrieved === 0
      ? "No supporting documents were retrieved."
      : "Documents retrieved by the evidence system."
  }
  isMissing={retrieved === null}
/>

        <StatCard
          label="RAG used for supplementation"
          value={formatStatus(evidence.ragUsedForSupplementation)}
          note="Whether RAG contributed supplementary tasks."
          isMissing={typeof evidence.ragUsedForSupplementation !== "boolean"}
        />

        <StatCard
          label="RAG used for classification"
          value={formatStatus(evidence.ragUsedForClassification)}
          note="Whether RAG contributed to task classification."
          isMissing={typeof evidence.ragUsedForClassification !== "boolean"}
        />

        <StatCard
          label="Scoring mode"
          value={scoringMode || "Not available"}
          isMissing={!scoringMode}
        />
      </dl>
    </section>
  );
}
