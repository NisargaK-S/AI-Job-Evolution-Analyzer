
"use client";

import { useEffect, useState } from "react";
import { ErrorBanner } from "@/components/banners/ErrorBanner";
import { useRouter } from "next/navigation";
import {
  analyzeOccupation,
  matchOccupation,
  getTitles,
  createAnalyzeRequest,
  ApiError,
} from "@/lib/api";
import { useForm, useWatch } from "react-hook-form";
import { z } from "zod";
import { zodResolver } from "@hookform/resolvers/zod";
import { useAnalysis } from "@/context/AnalysisContext";

const jobFormSchema = z.object({
  jobTitle: z.string().trim().min(1, "Please enter a job title."),
  description: z.string().optional(),
});

type JobFormValues = z.infer<typeof jobFormSchema>;

const LISTBOX_ID = "jobTitle-listbox";

export function JobForm() {
const {
  setAnalysisInput,
  setAnalysisResult,
  analysisInput,
} = useAnalysis();  
const router = useRouter();

const [isLoading, setIsLoading] = useState(false);
const [apiError, setApiError] = useState("");
const [isWarmingUp, setIsWarmingUp] = useState(false);

useEffect(() => {
  if (!isLoading) return;

  const timer = window.setTimeout(() => {
    setIsWarmingUp(true);
  }, 8000);

  return () => window.clearTimeout(timer);
}, [isLoading]);

  const [submitted, setSubmitted] = useState(false);
  const [skills, setSkills] = useState<string[]>([]);
  const [skillInput, setSkillInput] = useState("");
  const [isSuggestionsOpen, setIsSuggestionsOpen] = useState(false);
  const [activeIndex, setActiveIndex] = useState(-1);
  const [matchingTitles, setMatchingTitles] = useState<string[]>([]);
  const [occupationCandidates, setOccupationCandidates] = useState<
  {
    onetCode: string;
    onetTitle: string;
    similarityScore?: number | null;
    explanation?: string | null;
  }[]
>([]);

const [pendingInput, setPendingInput] = useState<{
  jobTitle: string;
  description?: string;
  skills: string[];
} | null>(null);

const [selectedOccupation, setSelectedOccupation] = useState("");

  const {
    register,
    handleSubmit,
    setValue,
    control,
    formState: { errors },
  } = useForm<JobFormValues>({
    resolver: zodResolver(jobFormSchema),
    defaultValues: {
      jobTitle: "",
      description: "",
    },
  });

  const jobTitleField = register("jobTitle");

  const jobTitleValue =
    useWatch({
      control,
      name: "jobTitle",
    }) ?? "";
  useEffect(() => {
  const query = jobTitleValue.trim();

  const timer = window.setTimeout(async () => {
    if (query.length < 2) {
      setMatchingTitles([]);
      return;
    }

    try {
      const response = await getTitles(query);
      setMatchingTitles(
        response.suggestions.map((item) => item.onetTitle)
      );
    } catch {
      setMatchingTitles([]);
    }
  }, query.length < 2 ? 0 : 300);

  return () => window.clearTimeout(timer);
}, [jobTitleValue]);
  const showSuggestions = isSuggestionsOpen && matchingTitles.length > 0;

  const selectSuggestion = (title: string) => {
    setValue("jobTitle", title, {
      shouldValidate: true,
      shouldDirty: true,
    });
    setIsSuggestionsOpen(false);
    setActiveIndex(-1);
    setSubmitted(false);
  };

  const addSkill = () => {
    const newSkill = skillInput.trim();

    if (!newSkill) return;

    const alreadyExists = skills.some(
      (skill) => skill.toLowerCase() === newSkill.toLowerCase()
    );

    if (alreadyExists) {
      setSkillInput("");
      return;
    }

    setSkills((previousSkills) => [...previousSkills, newSkill]);
    setSkillInput("");
    setSubmitted(false);
  };

  const removeSkill = (skillToRemove: string) => {
    setSkills((previousSkills) =>
      previousSkills.filter((skill) => skill !== skillToRemove)
    );
    setSubmitted(false);
  };

 const runAnalysis = async (
  input: {
    jobTitle: string;
    description?: string;
    skills: string[];
  },
  confirmedOnetCode?: string,
  confirmedOnetTitle?: string
) => {
  setIsLoading(true);
  setApiError("");
  setIsWarmingUp(false);

  try {
    const request = createAnalyzeRequest(
      input,
      confirmedOnetCode,
      confirmedOnetTitle
    );

    const result = await analyzeOccupation(request);

    setAnalysisResult(result);
    setPendingInput(null);
    setOccupationCandidates([]);
    setSelectedOccupation("");
    router.push("/results");
  } catch (error) {
    if (error instanceof ApiError) {
      setApiError(error.message);
    } else {
      setApiError("Something went wrong. Please try again.");
    }
  } finally {
    setIsLoading(false);
  }
};

const onSubmit = async (data: JobFormValues) => {
  const input = {
    jobTitle: data.jobTitle.trim(),
    description: data.description?.trim() || undefined,
    skills,
  };

  setAnalysisInput(input);
  setAnalysisResult(null);
  setSubmitted(false);
  setApiError("");
  setIsWarmingUp(false);
  setIsLoading(true);

  try {
    const match = await matchOccupation(input.jobTitle);
    const resolution = match.resolution;

    if (resolution.needsConfirmation) {
      setOccupationCandidates(resolution.candidates);
      setPendingInput(input);
      setSelectedOccupation("");
      return;
    }

    await runAnalysis(
      input,
      resolution.onetCode ?? undefined,
      resolution.onetTitle ?? undefined
    );
  } catch (error) {
    if (error instanceof ApiError) {
      setApiError(error.message);
    } else {
      setApiError("Something went wrong. Please try again.");
    }
  } finally {
    setIsLoading(false);
  }
};
const confirmOccupation = async () => {
  if (!pendingInput || !selectedOccupation) return;

  const candidate = occupationCandidates.find(
    (item) => item.onetCode === selectedOccupation
  );

  if (!candidate) return;

  await runAnalysis(
    pendingInput,
    candidate.onetCode,
    candidate.onetTitle
  );
};
  const inputClasses =
    "w-full rounded-lg border border-slate-300 bg-white px-4 py-3 text-slate-900 placeholder:text-slate-400 outline-none transition focus:border-blue-500 focus:ring-2 focus:ring-blue-100 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-100 dark:placeholder:text-slate-400 dark:focus:ring-blue-900";

  const labelClasses =
    "mb-2 block text-sm font-semibold text-slate-900 dark:text-slate-100";

  return (
    <form
      onSubmit={handleSubmit(onSubmit)}
      noValidate
      className="rounded-2xl border border-slate-200 bg-white p-6 shadow-lg dark:border-slate-800 dark:bg-slate-900 md:p-10"
    >
      <label htmlFor="jobTitle" className={labelClasses}>
        Job Title <span className="text-red-500">*</span>
      </label>

      <div className="relative">
        <input
          id="jobTitle"
          type="text"
          placeholder="e.g. Software Developer"
          autoComplete="off"
          role="combobox"
          aria-autocomplete="list"
          aria-expanded={showSuggestions}
          aria-controls={LISTBOX_ID}
          aria-activedescendant={
            showSuggestions && activeIndex >= 0
              ? `jobTitle-option-${activeIndex}`
              : undefined
          }
          {...jobTitleField}
          onChange={(event) => {
            jobTitleField.onChange(event);
            setIsSuggestionsOpen(true);
            setActiveIndex(-1);
          }}
          onBlur={(event) => {
            jobTitleField.onBlur(event);
            setIsSuggestionsOpen(false);
            setActiveIndex(-1);
          }}
          onKeyDown={(event) => {
            if (event.key === "ArrowDown") {
              if (matchingTitles.length === 0) return;
              event.preventDefault();
              setIsSuggestionsOpen(true);
              setActiveIndex((previous) =>
                previous < matchingTitles.length - 1 ? previous + 1 : 0
              );
            } else if (event.key === "ArrowUp") {
              if (matchingTitles.length === 0) return;
              event.preventDefault();
              setIsSuggestionsOpen(true);
              setActiveIndex((previous) =>
                previous > 0 ? previous - 1 : matchingTitles.length - 1
              );
            } else if (event.key === "Enter") {
              if (showSuggestions && activeIndex >= 0) {
                event.preventDefault();
                selectSuggestion(matchingTitles[activeIndex]);
              }
            } else if (event.key === "Escape") {
              if (showSuggestions) {
                event.preventDefault();
                setIsSuggestionsOpen(false);
                setActiveIndex(-1);
              }
            }
          }}
          className={inputClasses}
        />

        {showSuggestions && (
          <ul
            id={LISTBOX_ID}
            role="listbox"
            aria-label="Job title suggestions"
            className="absolute z-10 mt-1 max-h-60 w-full overflow-auto rounded-lg border border-slate-200 bg-white py-1 shadow-lg dark:border-slate-700 dark:bg-slate-800"
          >
            {matchingTitles.map((title, index) => (
              <li
                key={title}
                id={`jobTitle-option-${index}`}
                role="option"
                aria-selected={index === activeIndex}
                onMouseDown={(event) => {
                  event.preventDefault();
                  selectSuggestion(title);
                }}
                onMouseEnter={() => setActiveIndex(index)}
                className={`cursor-pointer px-4 py-2 text-sm text-slate-900 dark:text-slate-100 ${
                  index === activeIndex
                    ? "bg-blue-50 text-blue-700 dark:bg-blue-950 dark:text-blue-300"
                    : "hover:bg-slate-100 dark:hover:bg-slate-700"
                }`}
              >
                {title}
              </li>
            ))}
          </ul>
        )}
      </div>

      {errors.jobTitle && (
        <p className="mt-2 text-sm text-red-600">
          {errors.jobTitle.message}
        </p>
      )}

      <label htmlFor="description" className={`${labelClasses} mt-6`}>
        Job Description
        <span className="ml-2 font-normal text-slate-400">(Optional)</span>
      </label>

      <textarea
        id="description"
        rows={4}
        placeholder="Describe your daily responsibilities..."
        {...register("description")}
        className={`${inputClasses} resize-none`}
      />

      <label htmlFor="skills" className={`${labelClasses} mt-6`}>
        Your Skills
        <span className="ml-2 font-normal text-slate-400">(Optional)</span>
      </label>

      <div className="flex gap-2">
        <input
          id="skills"
          type="text"
          value={skillInput}
          onChange={(event) => setSkillInput(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === "Enter") {
              event.preventDefault();
              addSkill();
            }
          }}
          placeholder="Enter a skill, e.g. Java"
          className={`${inputClasses} min-w-0 flex-1`}
        />

        <button
          type="button"
          onClick={addSkill}
          className="rounded-lg bg-blue-600 px-5 py-3 font-semibold text-white transition hover:bg-blue-700"
        >
          Add
        </button>
      </div>

      {skills.length > 0 && (
        <div className="mt-4 flex flex-wrap gap-2">
          {skills.map((skill) => (
            <span
              key={skill}
              className="inline-flex items-center gap-2 rounded-full bg-blue-50 px-3 py-2 text-sm font-medium text-blue-700 dark:bg-blue-950 dark:text-blue-300"
            >
              {skill}

              <button
                type="button"
                onClick={() => removeSkill(skill)}
                aria-label={`Remove ${skill}`}
                className="font-bold text-blue-700 hover:text-red-600 dark:text-blue-300"
              >
                ×
              </button>
            </span>
          ))}
        </div>
      )}
    {pendingInput && (
  <div className="mt-6 rounded-xl border border-amber-300 bg-amber-50 p-5 dark:border-amber-800 dark:bg-amber-950">
    <h3 className="font-semibold text-amber-900 dark:text-amber-200">
      Confirm your occupation
    </h3>

    <p className="mt-2 text-sm text-amber-800 dark:text-amber-300">
      We found multiple possible occupations for{" "}
      <strong>{pendingInput.jobTitle}</strong>. Select the one that
      best describes your work.
    </p>

    <div className="mt-4 space-y-3">
      {occupationCandidates.map((candidate) => (
        <label
          key={candidate.onetCode}
          className="flex cursor-pointer items-start gap-3 rounded-lg border border-slate-200 bg-white p-3 dark:border-slate-700 dark:bg-slate-900"
        >
          <input
            type="radio"
            name="occupation"
            value={candidate.onetCode}
            checked={selectedOccupation === candidate.onetCode}
            onChange={() => setSelectedOccupation(candidate.onetCode)}
            className="mt-1"
          />

          <span>
            <span className="block font-medium text-slate-900 dark:text-slate-100">
              {candidate.onetTitle}
            </span>

            <span className="text-xs text-slate-500">
              O*NET code: {candidate.onetCode}
              {candidate.similarityScore != null &&
                ` • Match: ${(candidate.similarityScore * 100).toFixed(1)}%`}
            </span>

            {candidate.explanation && (
              <span className="mt-1 block text-sm text-slate-600 dark:text-slate-400">
                {candidate.explanation}
              </span>
            )}
          </span>
        </label>
      ))}
    </div>

    <button
      type="button"
      onClick={() => void confirmOccupation()}
      disabled={!selectedOccupation || isLoading}
      className="mt-5 w-full rounded-lg bg-blue-600 py-3 font-semibold text-white hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-50"
    >
      {isLoading ? "Analyzing..." : "Confirm Occupation & Analyze"}
    </button>
  </div>
)}
      {!pendingInput && (
  <button
    type="submit"
    disabled={isLoading}
    className="mt-8 w-full rounded-lg bg-blue-600 py-3.5 font-semibold text-white transition hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-60"
  >
    {isLoading ? "Matching occupation... Please wait" : "Analyze My Job"}
  </button>
)}

 {apiError && (
  <ErrorBanner
    variant="error"
    title="Analysis failed"
    message={apiError}
    onRetry={() => {
      void handleSubmit(onSubmit)();
    }}
  />
)}

{isWarmingUp && isLoading && (
  <ErrorBanner
    variant="info"
    title="Backend is taking longer than usual"
    message="The analysis service may be starting up. Please wait while we process your request."
  />
)}
      {submitted && (
        <div className="mt-4 rounded-lg border border-green-200 bg-green-50 p-4 text-sm text-green-800 dark:border-green-900 dark:bg-green-950 dark:text-green-200">
          <p className="font-semibold">
            Your job details have been saved successfully!
          </p>

          <p className="mt-2">
            <strong>Job Title:</strong> {analysisInput?.jobTitle}
          </p>

          <p className="mt-1">
            <strong>Description:</strong>{" "}
            {analysisInput?.description || "Not provided"}
          </p>

          <p className="mt-1">
            <strong>Skills:</strong>{" "}
            {analysisInput?.skills?.join(", ") || "Not provided"}
          </p>
        </div>
      )}

      <p className="mt-4 text-center text-xs text-slate-500 dark:text-slate-400">
        Analysis results are estimates, not predictions of job loss.
      </p>
    </form>
  );
}
