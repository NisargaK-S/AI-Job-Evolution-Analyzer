type CautionBannersProps = {
  scoreDifference?: number | null;
  fallbackUsed?: boolean;
  insufficientEvidence?: boolean;
};

export function CautionBanners({
  scoreDifference,
  fallbackUsed = false,
  insufficientEvidence = false,
}: CautionBannersProps) {
  const showScoreWarning =
    typeof scoreDifference === "number" &&
    Number.isFinite(scoreDifference) &&
    scoreDifference > 20;

  if (!showScoreWarning && !fallbackUsed && !insufficientEvidence) {
    return null;
  }

  return (
    <section
      aria-label="Analysis cautions"
      className="space-y-3"
    >
      {showScoreWarning && (
        <div
          role="status"
          className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-amber-900 dark:border-amber-900 dark:bg-amber-950 dark:text-amber-200"
        >
          <h3 className="font-semibold">
            Significant score difference
          </h3>
          <p className="mt-1 text-sm leading-6">
            The analysis shows a difference of {scoreDifference} points between
            the compared scores. Treat this difference with caution.
          </p>
        </div>
      )}

      {fallbackUsed && (
        <div
          role="status"
          className="rounded-xl border border-blue-200 bg-blue-50 p-4 text-blue-900 dark:border-blue-900 dark:bg-blue-950 dark:text-blue-200"
        >
          <h3 className="font-semibold">Fallback scoring was used</h3>
          <p className="mt-1 text-sm leading-6">
            Some information was unavailable, so an alternative scoring method
            was used. Results may be less reliable.
          </p>
        </div>
      )}

      {insufficientEvidence && (
        <div
          role="status"
          className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-amber-900 dark:border-amber-900 dark:bg-amber-950 dark:text-amber-200"
        >
          <h3 className="font-semibold">Insufficient evidence</h3>
          <p className="mt-1 text-sm leading-6">
            There is not enough supporting evidence for a confident analysis.
            Please interpret the results carefully.
          </p>
        </div>
      )}
    </section>
  );
}