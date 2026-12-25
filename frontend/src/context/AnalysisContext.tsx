
"use client";

import {
  createContext,
  useContext,
  useEffect,
  useState,
  type ReactNode,
} from "react";

import type { AnalyzeResponse } from "@/lib/api";


export interface AnalysisInput {
  jobTitle: string;
  description?: string;
  skills?: string[];
}

type AnalysisContextValue = {
  analysisInput: AnalysisInput | null;
  setAnalysisInput: (input: AnalysisInput | null) => void;

  analysisResult: AnalyzeResponse | null;
  setAnalysisResult: (result: AnalyzeResponse | null) => void;

  clearAnalysisInput: () => void;
  isHydrated: boolean;
};

const AnalysisContext = createContext<AnalysisContextValue | undefined>(
  undefined
);

const INPUT_STORAGE_KEY = "job-evolution-analysis-input";
const RESULT_STORAGE_KEY = "job-evolution-analysis-result";

export function AnalysisProvider({
  children,
}: {
  children: ReactNode;
}) {
  const [analysisInput, setAnalysisInput] =
    useState<AnalysisInput | null>(null);

  const [analysisResult, setAnalysisResult] =
    useState<AnalyzeResponse | null>(null);

  const [analysisResult, setAnalysisResult] =
    useState<AnalyzeResponse | null>(null);

  const [isHydrated, setIsHydrated] = useState(false);

  /* eslint-disable react-hooks/set-state-in-effect */
  useEffect(() => {
    try {
      const savedInput = sessionStorage.getItem(INPUT_STORAGE_KEY);
      const savedResult = sessionStorage.getItem(RESULT_STORAGE_KEY);
      const savedInput = sessionStorage.getItem(INPUT_STORAGE_KEY);
      const savedResult = sessionStorage.getItem(RESULT_STORAGE_KEY);

      if (savedInput) {
        setAnalysisInput(JSON.parse(savedInput) as AnalysisInput);
      }

      if (savedResult) {
        setAnalysisResult(JSON.parse(savedResult) as AnalyzeResponse);
      }
    } catch {
      sessionStorage.removeItem(INPUT_STORAGE_KEY);
      sessionStorage.removeItem(RESULT_STORAGE_KEY);
      sessionStorage.removeItem(INPUT_STORAGE_KEY);
      sessionStorage.removeItem(RESULT_STORAGE_KEY);
    } finally {
      setIsHydrated(true);
    }
  }, []);
  /* eslint-enable react-hooks/set-state-in-effect */

  useEffect(() => {
    if (!isHydrated) return;

    if (analysisInput) {
      sessionStorage.setItem(
        INPUT_STORAGE_KEY,
        JSON.stringify(analysisInput)
      );
    } else {
      sessionStorage.removeItem(INPUT_STORAGE_KEY);
    }

    if (analysisResult) {
      sessionStorage.setItem(
        RESULT_STORAGE_KEY,
        JSON.stringify(analysisResult)
      );
      sessionStorage.setItem(
        INPUT_STORAGE_KEY,
        JSON.stringify(analysisInput)
      );
    } else {
      sessionStorage.removeItem(INPUT_STORAGE_KEY);
    }

    if (analysisResult) {
      sessionStorage.setItem(
        RESULT_STORAGE_KEY,
        JSON.stringify(analysisResult)
      );
    } else {
      sessionStorage.removeItem(RESULT_STORAGE_KEY);
      sessionStorage.removeItem(RESULT_STORAGE_KEY);
    }
  }, [analysisInput, analysisResult, isHydrated]);
  }, [analysisInput, analysisResult, isHydrated]);

  const clearAnalysisInput = () => {
    setAnalysisInput(null);
    setAnalysisResult(null);
    setAnalysisResult(null);
  };

  return (
    <AnalysisContext.Provider
      value={{
        analysisInput,
        setAnalysisInput,
        analysisResult,
        setAnalysisResult,
        analysisResult,
        setAnalysisResult,
        clearAnalysisInput,
        isHydrated,
      }}
    >
      {children}
    </AnalysisContext.Provider>
  );
}

export function useAnalysis() {
  const context = useContext(AnalysisContext);

  if (!context) {
    throw new Error(
      "useAnalysis must be used within an AnalysisProvider"
    );
  }

  return context;
}
