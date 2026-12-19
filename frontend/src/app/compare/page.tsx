
"use client";

import { useState, type FormEvent } from "react";
import { Navbar } from "@/components/layout/Navbar";
import { Footer } from "@/components/layout/Footer";

interface JobInputState {
  jobTitle: string;
  description: string;
  skills: string[];
  skillInput: string;
}

type JobKey = "A" | "B";

type FormErrors = {
  A?: string;
  B?: string;
};

const EMPTY_JOB: JobInputState = {
  jobTitle: "",
  description: "",
  skills: [],
  skillInput: "",
};

const inputClasses =
  "w-full rounded-lg border border-slate-300 bg-white px-4 py-3 text-slate-900 placeholder:text-slate-400 outline-none transition focus:border-blue-500 focus:ring-2 focus:ring-blue-100 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-100 dark:placeholder:text-slate-400 dark:focus:ring-blue-900";

type JobSectionProps = {
  jobKey: JobKey;
  job: JobInputState;
  error?: string;
  onChange: (changes: Partial<JobInputState>) => void;
};

function JobSection({ jobKey, job, error, onChange }: JobSectionProps) {
  const prefix = `job${jobKey}`;
  const errorId = `${prefix}-title-error`;

  const addSkill = () => {
    const newSkill = job.skillInput.trim();

    if (!newSkill) return;

    const alreadyExists = job.skills.some(
      (skill) => skill.toLowerCase() === newSkill.toLowerCase()
    );

    onChange({
      skills: alreadyExists ? job.skills : [...job.skills, newSkill],
      skillInput: "",
    });
  };

  const removeSkill = (skillToRemove: string) => {
    onChange({
      skills: job.skills.filter((skill) => skill !== skillToRemove),
    });
  };

  return (
    <fieldset className="min-w-0 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm dark:border-slate-800 dark:bg-slate-900 md:p-8">
      <legend className="px-2 text-lg font-bold text-slate-900 dark:text-slate-100">
        Job {jobKey}
      </legend>

      <label
        htmlFor={`${prefix}-title`}
        className="mb-2 block text-sm font-semibold text-slate-900 dark:text-slate-100"
      >
        Job Title <span className="text-red-500">*</span>
      </label>

      <input
        id={`${prefix}-title`}
        type="text"
        value={job.jobTitle}
        onChange={(event) => onChange({ jobTitle: event.target.value })}
        placeholder={
          jobKey === "A" ? "e.g. Software Developer" : "e.g. Data Analyst"
        }
        aria-required="true"
        aria-invalid={error ? "true" : "false"}
        aria-describedby={error ? errorId : undefined}
        className={`${inputClasses} ${
          error ? "border-red-400 focus:border-red-500 focus:ring-red-100" : ""
        }`}
      />

      {error && (
        <p id={errorId} className="mt-2 text-sm text-red-600">
          {error}
        </p>
      )}

      <label
        htmlFor={`${prefix}-description`}
        className="mb-2 mt-6 block text-sm font-semibold text-slate-900 dark:text-slate-100"
      >
        Job Description
        <span className="ml-2 font-normal text-slate-500 dark:text-slate-400">
          (Optional)
        </span>
      </label>

      <textarea
        id={`${prefix}-description`}
        rows={4}
        value={job.description}
        onChange={(event) => onChange({ description: event.target.value })}
        placeholder="Describe the daily responsibilities..."
        className={`${inputClasses} resize-none`}
      />

      <label
        htmlFor={`${prefix}-skills`}
        className="mb-2 mt-6 block text-sm font-semibold text-slate-900 dark:text-slate-100"
      >
        Skills
        <span className="ml-2 font-normal text-slate-500 dark:text-slate-400">
          (Optional)
        </span>
      </label>

      <div className="flex gap-2">
        <input
          id={`${prefix}-skills`}
          type="text"
          value={job.skillInput}
          onChange={(event) => onChange({ skillInput: event.target.value })}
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
          className="rounded-lg bg-blue-600 px-5 py-3 font-semibold text-white transition hover:bg-blue-700 focus:outline-none focus-visible:ring-2 focus-visible:ring-blue-500 focus-visible:ring-offset-2"
        >
          Add
        </button>
      </div>

      {job.skills.length > 0 && (
        <ul
          aria-label={`Skills added for Job ${jobKey}`}
          className="mt-4 flex flex-wrap gap-2"
        >
          {job.skills.map((skill) => (
            <li
              key={skill}
              className="inline-flex max-w-full items-center gap-2 rounded-full bg-blue-50 px-3 py-2 text-sm font-medium text-blue-700 dark:bg-blue-950 dark:text-blue-300"
            >
              <span className="break-all">{skill}</span>
              <button
                type="button"
                onClick={() => removeSkill(skill)}
                aria-label={`Remove ${skill} from Job ${jobKey}`}
                className="font-bold text-blue-700 hover:text-red-600 focus:outline-none focus-visible:ring-2 focus-visible:ring-blue-500 dark:text-blue-300"
              >
                ×
              </button>
            </li>
          ))}
        </ul>
      )}
    </fieldset>
  );
}

export default function ComparePage() {
  const [jobA, setJobA] = useState<JobInputState>(EMPTY_JOB);
  const [jobB, setJobB] = useState<JobInputState>(EMPTY_JOB);
  const [errors, setErrors] = useState<FormErrors>({});
  const [isReady, setIsReady] = useState(false);

  const updateJobA = (changes: Partial<JobInputState>) => {
    setJobA((previous) => ({ ...previous, ...changes }));
    setIsReady(false);
    if (changes.jobTitle !== undefined) {
      setErrors((previous) => ({ ...previous, A: undefined }));
    }
  };

  const updateJobB = (changes: Partial<JobInputState>) => {
    setJobB((previous) => ({ ...previous, ...changes }));
    setIsReady(false);
    if (changes.jobTitle !== undefined) {
      setErrors((previous) => ({ ...previous, B: undefined }));
    }
  };

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();

    const newErrors: FormErrors = {};

    if (!jobA.jobTitle.trim()) {
      newErrors.A = "Please enter a job title for Job A.";
    }
    if (!jobB.jobTitle.trim()) {
      newErrors.B = "Please enter a job title for Job B.";
    }

    setErrors(newErrors);

    if (newErrors.A || newErrors.B) {
      setIsReady(false);
      return;
    }

    // Backend comparison is not connected yet.
    setIsReady(true);
  };

  const hasErrors = Boolean(errors.A || errors.B);
  const handleReset = () => {
  setJobA(EMPTY_JOB);
  setJobB(EMPTY_JOB);
  setErrors({});
  setIsReady(false);
};

  return (
    <div className="min-h-screen bg-[#f8fafc] text-slate-900 dark:bg-slate-950 dark:text-slate-100">
      <Navbar />

      <main className="mx-auto max-w-6xl px-6 py-12 md:py-16">
        <div className="text-center">
          <h1 className="text-3xl font-bold tracking-tight md:text-5xl">
            Compare Two Jobs
          </h1>
          <p className="mx-auto mt-4 max-w-2xl text-base leading-8 text-slate-600 dark:text-slate-300">
            Enter two jobs to compare their AI exposure estimates side by side.
            The comparison looks at estimated exposure, not job loss, so it
            doesn&apos;t say that any job will disappear or be replaced.
          </p>
        </div>

        <form onSubmit={handleSubmit} noValidate className="mt-10">
          {hasErrors && (
            <div
              role="alert"
              className="mb-6 rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-800 dark:border-red-900 dark:bg-red-950 dark:text-red-200"
            >
              Please enter a job title for both jobs before comparing.
            </div>
          )}

          <div className="grid gap-6 md:grid-cols-2">
            <JobSection
              jobKey="A"
              job={jobA}
              error={errors.A}
              onChange={updateJobA}
            />
            <JobSection
              jobKey="B"
              job={jobB}
              error={errors.B}
              onChange={updateJobB}
            />
          </div>

          <div className="mt-8 flex flex-wrap justify-center gap-4">
  <button
    type="submit"
    className="w-full rounded-lg bg-blue-600 px-10 py-3.5 font-semibold text-white shadow-lg shadow-blue-200 transition hover:bg-blue-700 focus:outline-none focus-visible:ring-2 focus-visible:ring-blue-500 focus-visible:ring-offset-2 sm:w-auto"
  >
    Compare Jobs
  </button>

  <button
    type="button"
    onClick={handleReset}
    className="w-full rounded-lg border border-slate-300 bg-white px-10 py-3.5 font-semibold text-slate-700 transition hover:bg-slate-100 focus:outline-none focus-visible:ring-2 focus-visible:ring-blue-500 focus-visible:ring-offset-2 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 dark:hover:bg-slate-700 sm:w-auto"
  >
    Reset
  </button>
</div>

          <div role="status" aria-live="polite">
            {isReady && (
              <p className="mx-auto mt-6 max-w-2xl rounded-lg border border-blue-200 bg-blue-50 p-4 text-center text-sm text-blue-900 dark:border-blue-900 dark:bg-blue-950 dark:text-blue-200">
                Both jobs are ready to compare. The comparison isn&apos;t
                connected to the backend yet, so no results are shown.
              </p>
            )}
          </div>
        </form>
      </main>

      <Footer />
    </div>
  );
}
