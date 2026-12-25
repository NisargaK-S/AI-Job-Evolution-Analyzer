
"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { useForm, useWatch } from "react-hook-form";
import { z } from "zod";
import { zodResolver } from "@hookform/resolvers/zod";

import { useAnalysis } from "@/context/AnalysisContext";
import {
  ApiError,
  getTitles,
  matchOccupation,
  analyzeJobWithBackend,
  type MatchResponse,
  type AnalyzeRequest,
} from "@/lib/api";

const jobFormSchema = z.object({
  jobTitle: z.string().trim().min(1, "Please enter a job title."),
  description: z.string().optional(),
});

type JobFormValues = z.infer<typeof jobFormSchema>;

type Candidate = MatchResponse["resolution"]["candidates"][number];

type TitleSuggestion = Awaited<
  ReturnType<typeof getTitles>
>["suggestions"][number];

const LISTBOX_ID = "jobTitle-listbox";

function getApiErrorMessage(
  error: unknown,
  fallback: string
): string {
  if (error instanceof ApiError && error.type === "rate-limited") {
    return error.retryAfter
      ? `${error.message} Please try again after ${error.retryAfter}.`
      : `${error.message} Please try again later.`;
  }

  return error instanceof Error ? error.message : fallback;
}

export function JobForm() {
  const router = useRouter();

  const {
    setAnalysisInput,
    setAnalysisResult,
    analysisInput,
  } = useAnalysis();

  const [skills, setSkills] = useState<string[]>([]);
  const [skillInput, setSkillInput] = useState("");

  const [isSuggestionsOpen, setIsSuggestionsOpen] = useState(false);
  const [activeIndex, setActiveIndex] = useState(-1);

  const [titleSuggestions, setTitleSuggestions] = useState<{
    query: string;
    items: TitleSuggestion[];
  }>({
    query: "",
    items: [],
  });

  const [loadingQuery, setLoadingQuery] = useState("");
  const [suggestionError, setSuggestionError] = useState("");

  const [resolution, setResolution] = useState<
    MatchResponse["resolution"] | null
  >(null);

  const [isLoading, setIsLoading] = useState(false);
  const [loadingMessage, setLoadingMessage] = useState("");
  const [errorMessage, setErrorMessage] = useState("");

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

  const query = jobTitleValue.trim();

  useEffect(() => {
  if (query.length < 2) return;

    let cancelled = false;

    const timeoutId = setTimeout(async () => {
      setLoadingQuery(query);
      setSuggestionError("");

      try {
        const response = await getTitles(query);

        if (!cancelled) {
          setTitleSuggestions({
            query,
            items: response.suggestions ?? [],
          });
        }
      } catch (error) {
        if (!cancelled) {
          setTitleSuggestions({
            query,
            items: [],
          });

          if (error instanceof ApiError && error.type === "rate-limited") {
            setSuggestionError(
              getApiErrorMessage(
                error,
                "Job title suggestions are temporarily unavailable."
              )
            );
          }
        }
      } finally {
        if (!cancelled) {
          setLoadingQuery("");
        }
      }
    }, 300);

    return () => {
      cancelled = true;
      clearTimeout(timeoutId);
    };
  }, [query]);

  const matchingTitles =
    query.length >= 2 && titleSuggestions.query === query
      ? titleSuggestions.items
      : [];

  const isLoadingTitles =
    query.length >= 2 && loadingQuery === query;

  const showSuggestions =
    isSuggestionsOpen && matchingTitles.length > 0;

  const selectSuggestion = (title: string) => {
    setValue("jobTitle", title, {
      shouldValidate: true,
      shouldDirty: true,
    });

    setIsSuggestionsOpen(false);
    setActiveIndex(-1);
    setResolution(null);
    setErrorMessage("");
    setSuggestionError("");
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
  };

  const removeSkill = (skillToRemove: string) => {
    setSkills((previousSkills) =>
      previousSkills.filter((skill) => skill !== skillToRemove)
    );
  };

  const runAnalysis = async (
    jobData: JobFormValues,
    candidate?: Candidate,
    forceCustom = false
  ) => {
    setIsLoading(true);
    setErrorMessage("");
    setLoadingMessage("Analyzing your job...");

    const request: AnalyzeRequest = {
      jobTitle: jobData.jobTitle.trim(),
      description: jobData.description?.trim() || "",
      skills,
      forceCustom,
      ...(candidate
        ? {
            confirmedOnetCode: candidate.onetCode,
            confirmedOnetTitle: candidate.onetTitle,
          }
        : {}),
    };

    try {
      const result = await analyzeJobWithBackend(request);

      setAnalysisInput({
        jobTitle: request.jobTitle,
        description: request.description || undefined,
        skills,
      });

      setAnalysisResult(result);

      router.push("/results");
    } catch (error) {
      setErrorMessage(
        getApiErrorMessage(
          error,
          "Analysis failed. Please try again."
        )
      );
    } finally {
      setIsLoading(false);
      setLoadingMessage("");
    }
  };

  const onSubmit = async (data: JobFormValues) => {
    setIsLoading(true);
    setErrorMessage("");
    setResolution(null);
    setAnalysisResult(null);

    const input = {
      jobTitle: data.jobTitle.trim(),
      description: data.description?.trim() || undefined,
      skills,
    };

    setAnalysisInput(input);

    try {
      setLoadingMessage("Finding the matching occupation...");

      const matchResponse = await matchOccupation({
        jobTitle: input.jobTitle,
      });

      const matchedResolution = matchResponse.resolution;

      setResolution(matchedResolution);

      if (
        !matchedResolution.needsConfirmation &&
        matchedResolution.onetCode &&
        matchedResolution.onetTitle
      ) {
        await runAnalysis(data, {
          onetCode: matchedResolution.onetCode,
          onetTitle: matchedResolution.onetTitle,
        });

        return;
      }

      setIsLoading(false);
      setLoadingMessage("");
    } catch (error) {
      setErrorMessage(
        getApiErrorMessage(
          error,
          "Unable to find a matching occupation. Please try again."
        )
      );

      setIsLoading(false);
      setLoadingMessage("");
    }
  };

  const handleCandidateSelection = async (candidate: Candidate) => {
    const currentInput = {
      jobTitle: analysisInput?.jobTitle || jobTitleValue.trim(),
      description: analysisInput?.description || "",
    };

    await runAnalysis(
      {
        jobTitle: currentInput.jobTitle,
        description: currentInput.description,
      },
      candidate
    );
  };

  const handleCustomAnalysis = async () => {
    const currentInput = {
      jobTitle: analysisInput?.jobTitle || jobTitleValue.trim(),
      description: analysisInput?.description || "",
    };

    await runAnalysis(
      {
        jobTitle: currentInput.jobTitle,
        description: currentInput.description,
      },
      undefined,
      true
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
            setResolution(null);
            setErrorMessage("");
            setSuggestionError("");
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
                previous < matchingTitles.length - 1
                  ? previous + 1
                  : 0
              );
            } else if (event.key === "ArrowUp") {
              if (matchingTitles.length === 0) return;

              event.preventDefault();
              setIsSuggestionsOpen(true);

              setActiveIndex((previous) =>
                previous > 0
                  ? previous - 1
                  : matchingTitles.length - 1
              );
            } else if (event.key === "Enter") {
              if (showSuggestions && activeIndex >= 0) {
                event.preventDefault();
                selectSuggestion(
                  matchingTitles[activeIndex].onetTitle
                );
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
            {matchingTitles.map((suggestion, index) => (
              <li
                key={suggestion.onetCode}
                id={`jobTitle-option-${index}`}
                role="option"
                aria-selected={index === activeIndex}
                onMouseDown={(event) => {
                  event.preventDefault();
                  selectSuggestion(suggestion.onetTitle);
                }}
                onMouseEnter={() => setActiveIndex(index)}
                className={`cursor-pointer px-4 py-2 text-sm text-slate-900 dark:text-slate-100 ${
                  index === activeIndex
                    ? "bg-blue-50 text-blue-700 dark:bg-blue-950 dark:text-blue-300"
                    : "hover:bg-slate-100 dark:hover:bg-slate-700"
                }`}
              >
                {suggestion.onetTitle}
              </li>
            ))}
          </ul>
        )}

        {isSuggestionsOpen &&
          query.length >= 2 &&
          isLoadingTitles && (
            <p className="mt-2 text-xs text-slate-500">
              Loading job title suggestions...
            </p>
          )}

        {suggestionError && (
          <p role="status" className="mt-2 text-xs text-amber-700 dark:text-amber-300">
            {suggestionError}
          </p>
        )}
      </div>

      {errors.jobTitle && (
        <p className="mt-2 text-sm text-red-600">
          {errors.jobTitle.message}
        </p>
      )}

      <label htmlFor="description" className={`${labelClasses} mt-6`}>
        Job Description
        <span className="ml-2 font-normal text-slate-400">
          (Optional)
        </span>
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
        <span className="ml-2 font-normal text-slate-400">
          (Optional)
        </span>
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

      <button
        type="submit"
        disabled={isLoading}
        className="mt-8 w-full rounded-lg bg-blue-600 py-3.5 font-semibold text-white transition hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-60"
      >
        {isLoading ? "Please wait..." : "Analyze My Job"}
      </button>

      {isLoading && loadingMessage && (
        <p className="mt-4 text-center text-sm text-blue-600 dark:text-blue-400">
          {loadingMessage}
        </p>
      )}

      {errorMessage && (
        <div
          role="alert"
          className="mt-4 rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-700 dark:border-red-900 dark:bg-red-950 dark:text-red-300"
        >
          {errorMessage}
        </div>
      )}

      {resolution?.needsConfirmation && (
        <div className="mt-6 rounded-lg border border-amber-200 bg-amber-50 p-5 dark:border-amber-900 dark:bg-amber-950">
          <h3 className="font-semibold text-amber-900 dark:text-amber-200">
            Confirm your occupation
          </h3>

          <p className="mt-2 text-sm text-amber-800 dark:text-amber-300">
            We found multiple possible matches for &quot;
            {resolution.inputTitle}
            &quot;. Select the occupation that best describes your job.
          </p>

          <div className="mt-4 space-y-3">
            {resolution.candidates.map((candidate) => (
              <button
                key={candidate.onetCode}
                type="button"
                disabled={isLoading}
                onClick={() => handleCandidateSelection(candidate)}
                className="w-full rounded-lg border border-slate-200 bg-white p-4 text-left transition hover:border-blue-500 hover:bg-blue-50 disabled:opacity-60 dark:border-slate-700 dark:bg-slate-900 dark:hover:bg-slate-800"
              >
                <span className="block font-semibold text-slate-900 dark:text-slate-100">
                  {candidate.onetTitle}
                </span>

                <span className="mt-1 block text-xs text-slate-500 dark:text-slate-400">
                  O*NET Code: {candidate.onetCode}
                </span>

                {candidate.explanation && (
                  <span className="mt-2 block text-sm text-slate-600 dark:text-slate-300">
                    {candidate.explanation}
                  </span>
                )}
              </button>
            ))}
          </div>

          {resolution.candidates.length === 0 && (
            <p className="mt-3 text-sm text-amber-800 dark:text-amber-300">
              No standard occupation match was found. You can continue with
              a custom job title.
            </p>
          )}

          <button
            type="button"
            disabled={isLoading}
            onClick={handleCustomAnalysis}
            className="mt-4 w-full rounded-lg border border-slate-300 px-4 py-3 text-sm font-semibold text-slate-700 transition hover:bg-white disabled:opacity-60 dark:border-slate-700 dark:text-slate-200 dark:hover:bg-slate-900"
          >
            Continue with custom job title
          </button>
        </div>
      )}

      <p className="mt-4 text-center text-xs text-slate-500 dark:text-slate-400">
        Analysis results are estimates, not predictions of job loss.
      </p>
    </form>
  );
}
