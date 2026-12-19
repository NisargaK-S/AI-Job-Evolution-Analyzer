
type SkeletonProps = {
  className?: string;
  lines?: number;
};

export function Skeleton({
  className = "",
  lines = 1,
}: SkeletonProps) {
  return (
    <div
      aria-hidden="true"
      className={`animate-pulse space-y-3 ${className}`}
    >
      {Array.from({ length: Math.max(1, lines) }, (_, index) => (
        <div
          key={index}
          className={`h-4 rounded-md bg-slate-200 dark:bg-slate-700 ${
            index === lines - 1 && lines > 1 ? "w-3/4" : "w-full"
          }`}
        />
      ))}
    </div>
  );
}
