type ErrorBannerVariant = "error" | "warning" | "info";

type ErrorBannerProps = {
  variant?: ErrorBannerVariant;
  title: string;
  message: string;
  onRetry?: () => void;
  retryLabel?: string;
  className?: string;
};

const VARIANT_STYLES: Record<
  ErrorBannerVariant,
  {
    container: string;
    icon: string;
    iconSymbol: string;
    text: string;
    button: string;
    label: string;
    role: "alert" | "status";
  }
> = {
  error: {
    container: "border-red-200 bg-red-50",
    icon: "bg-red-600 text-white",
    iconSymbol: "!",
    text: "text-red-900",
    button:
      "border-red-300 bg-white text-red-800 hover:bg-red-100 focus-visible:ring-red-500",
    label: "Error",
    role: "alert",
  },
  warning: {
    container: "border-amber-200 bg-amber-50",
    icon: "bg-amber-500 text-white",
    iconSymbol: "!",
    text: "text-amber-900",
    button:
      "border-amber-300 bg-white text-amber-900 hover:bg-amber-100 focus-visible:ring-amber-500",
    label: "Warning",
    role: "status",
  },
  info: {
    container: "border-blue-200 bg-blue-50",
    icon: "bg-blue-600 text-white",
    iconSymbol: "i",
    text: "text-blue-900",
    button:
      "border-blue-300 bg-white text-blue-800 hover:bg-blue-100 focus-visible:ring-blue-500",
    label: "Information",
    role: "status",
  },
};

export function ErrorBanner({
  variant = "error",
  title,
  message,
  onRetry,
  retryLabel = "Retry",
  className = "",
}: ErrorBannerProps) {
  const styles = VARIANT_STYLES[variant];

  return (
    <div
      role={styles.role}
      className={`flex w-full flex-col gap-4 rounded-xl border p-4 sm:flex-row sm:items-start md:p-5 ${styles.container} ${styles.text} ${className}`}
    >
      <div className="flex min-w-0 flex-1 items-start gap-3">
        <span
          aria-hidden="true"
          className={`flex h-7 w-7 shrink-0 items-center justify-center rounded-full text-sm font-bold ${styles.icon}`}
        >
          {styles.iconSymbol}
        </span>

        <div className="min-w-0">
          <h2 className="text-base font-bold">
            <span className="sr-only">{styles.label}: </span>
            {title}
          </h2>
          <p className="mt-1 break-words text-sm leading-6">{message}</p>
        </div>
      </div>

      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className={`w-full shrink-0 rounded-lg border px-4 py-2 text-sm font-semibold transition focus:outline-none focus-visible:ring-2 focus-visible:ring-offset-2 sm:w-auto ${styles.button}`}
        >
          {retryLabel}
        </button>
      )}
    </div>
  );
}