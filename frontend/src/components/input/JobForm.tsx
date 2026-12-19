"use client";

import { useState } from "react";
import { useForm, useWatch } from "react-hook-form";
import { z } from "zod";
import { zodResolver } from "@hookform/resolvers/zod";
import { useAnalysis } from "@/context/AnalysisContext";

const jobFormSchema = z.object({
  jobTitle: z.string().trim().min(1, "Please enter a job title."),
  description: z.string().optional(),
});

type JobFormValues = z.infer<typeof jobFormSchema>;

// Temporary static list; replace when the backend provides a titles source
const JOB_TITLE_SUGGESTIONS = [
  "Software Developer",
  "Data Analyst",
  "Data Scientist",
  "Web Developer",
  "AI Engineer",
  "Machine Learning Engineer",
  "Database Administrator",
  "Network Administrator",
  "Cybersecurity Analyst",
  "Teacher",
  "Nurse",
  "Chef",
  "Plumber",
  "Accountant",
];

const LISTBOX_ID = "jobTitle-listbox";

export function JobForm() {
  const { setAnalysisInput, analysisInput } = useAnalysis();

  const [submitted, setSubmitted] = useState(false);
  const [skills, setSkills] = useState<string[]>([]);
  const [skillInput, setSkillInput] = useState("");
  const [isSuggestionsOpen, setIsSuggestionsOpen] = useState(false);
  const [activeIndex, setActiveIndex] = useState(-1);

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

  // Keep React Hook Form's handlers and add our own on top
  const jobTitleField = register("jobTitle");
  const jobTitleValue =
  useWatch({
    control,
    name: "jobTitle",
  }) ?? "";

  const query = jobTitleValue.trim().toLowerCase();
  const matchingTitles = query
    ? JOB_TITLE_SUGGESTIONS.filter((title) =>
        title.toLowerCase().includes(query)
      )
    : [];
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

  const onSubmit = (data: JobFormValues) => {
    setAnalysisInput({
      jobTitle: data.jobTitle.trim(),
      description: data.description?.trim() || undefined,
      skills,
    });

    setSubmitted(true);
  };

  return (
    <form
      onSubmit={handleSubmit(onSubmit)}
      noValidate
      className="rounded-2xl border border-slate-200 bg-white p-6 shadow-lg md:p-10"
    >
      <label
        htmlFor="jobTitle"
        className="mb-2 block text-sm font-semibold text-slate-900"
      >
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
              // Only intercept Enter when a suggestion is highlighted;
              // otherwise let the form submit with the typed title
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
          className="w-full rounded-lg border border-slate-300 px-4 py-3 text-slate-900 placeholder:text-slate-400 outline-none transition focus:border-blue-500 focus:ring-2 focus:ring-blue-100"
        />

        {showSuggestions && (
          <ul
            id={LISTBOX_ID}
            role="listbox"
            aria-label="Job title suggestions"
            className="absolute z-10 mt-1 max-h-60 w-full overflow-auto rounded-lg border border-slate-200 bg-white py-1 shadow-lg"
          >
            {matchingTitles.map((title, index) => (
              <li
                key={title}
                id={`jobTitle-option-${index}`}
                role="option"
                aria-selected={index === activeIndex}
                // mouseDown (not click) so the input keeps focus and
                // onBlur does not close the list before the selection
                onMouseDown={(event) => {
                  event.preventDefault();
                  selectSuggestion(title);
                }}
                onMouseEnter={() => setActiveIndex(index)}
                className={`cursor-pointer px-4 py-2 text-sm text-slate-900 ${
                  index === activeIndex ? "bg-blue-50 text-blue-700" : ""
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

      <label
        htmlFor="description"
        className="mb-2 mt-6 block text-sm font-semibold text-slate-900"
      >
        Job Description
        <span className="ml-2 font-normal text-slate-400">(Optional)</span>
      </label>

      <textarea
        id="description"
        rows={4}
        placeholder="Describe your daily responsibilities..."
        {...register("description")}
        className="w-full resize-none rounded-lg border border-slate-300 px-4 py-3 text-slate-900 placeholder:text-slate-400 outline-none transition focus:border-blue-500 focus:ring-2 focus:ring-blue-100"
      />

      <label
        htmlFor="skills"
        className="mb-2 mt-6 block text-sm font-semibold text-slate-900"
      >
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
          className="min-w-0 flex-1 rounded-lg border border-slate-300 px-4 py-3 text-slate-900 placeholder:text-slate-400 outline-none transition focus:border-blue-500 focus:ring-2 focus:ring-blue-100"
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
              className="inline-flex items-center gap-2 rounded-full bg-blue-50 px-3 py-2 text-sm font-medium text-blue-700"
            >
              {skill}

              <button
                type="button"
                onClick={() => removeSkill(skill)}
                aria-label={`Remove ${skill}`}
                className="font-bold text-blue-700 hover:text-red-600"
              >
                ×
              </button>
            </span>
          ))}
        </div>
      )}

      <button
        type="submit"
        className="mt-8 w-full rounded-lg bg-blue-600 py-3.5 font-semibold text-white transition hover:bg-blue-700"
      >
        Analyze My Job
      </button>

      {submitted && (
        <div className="mt-4 rounded-lg border border-green-200 bg-green-50 p-4 text-sm text-green-800">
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

      <p className="mt-4 text-center text-xs text-slate-500">
        Analysis results are estimates, not predictions of job loss.
      </p>
    </form>
  );
}