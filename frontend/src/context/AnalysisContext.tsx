
"use client";

import {
  createContext,
  useContext,
  useEffect,
  useState,
  type ReactNode,
} from "react";

// Information entered by the user
export interface AnalysisInput {
  jobTitle: string;
  description?: string;
  skills?: string[];
}

// Information that our context will share
type AnalysisContextValue = {
  analysisInput: AnalysisInput | null;
  setAnalysisInput: (input: AnalysisInput | null) => void;
  clearAnalysisInput: () => void;
  isHydrated: boolean;
};

// Create the context
const AnalysisContext = createContext<AnalysisContextValue | undefined>(
  undefined
);

const STORAGE_KEY = "job-evolution-analysis-input";

// Provider component
export function AnalysisProvider({ children }: { children: ReactNode }) {
  const [analysisInput, setAnalysisInput] = useState<AnalysisInput | null>(
    null
  );

  const [isHydrated, setIsHydrated] = useState(false);

  // Load previously saved information from sessionStorage
  useEffect(() => {
    try {
      const savedInput = sessionStorage.getItem(STORAGE_KEY);

      if (savedInput) {
  // Restoring saved data from sessionStorage when the provider mounts.
  // This state update is intentional.
  // eslint-disable-next-line react-hooks/set-state-in-effect
  setAnalysisInput(JSON.parse(savedInput) as AnalysisInput);
}
    } catch {
      sessionStorage.removeItem(STORAGE_KEY);
    } finally {
      setIsHydrated(true);
    }
  }, []);

  // Save information whenever it changes
  useEffect(() => {
    if (!isHydrated) return;

    if (analysisInput) {
      sessionStorage.setItem(STORAGE_KEY, JSON.stringify(analysisInput));
    } else {
      sessionStorage.removeItem(STORAGE_KEY);
    }
  }, [analysisInput, isHydrated]);

  // Clear saved information
  const clearAnalysisInput = () => {
    setAnalysisInput(null);
  };

  return (
    <AnalysisContext.Provider
      value={{
        analysisInput,
        setAnalysisInput,
        clearAnalysisInput,
        isHydrated,
      }}
    >
      {children}
    </AnalysisContext.Provider>
  );
}

// Custom hook to access the context
export function useAnalysis() {
  const context = useContext(AnalysisContext);

  if (!context) {
    throw new Error("useAnalysis must be used inside AnalysisProvider");
  }

  return context;
}
