
"use client";

import { QueryClientProvider } from "@tanstack/react-query";
import { queryClient } from "@/lib/queryClient";
import { AnalysisProvider } from "@/context/AnalysisContext";

export default function Providers({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <QueryClientProvider client={queryClient}>
      <AnalysisProvider>{children}</AnalysisProvider>
    </QueryClientProvider>
  );
}
