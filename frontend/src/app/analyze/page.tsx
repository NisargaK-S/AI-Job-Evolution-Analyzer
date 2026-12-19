
import { Navbar } from "@/components/layout/Navbar";
import { Footer } from "@/components/layout/Footer";
import { JobForm } from "@/components/input/JobForm";

export default function AnalyzePage() {
  return (
    <>
      <Navbar />

      <main className="flex-1 bg-slate-50 px-6 py-16 dark:bg-slate-950">
        <div className="mx-auto max-w-3xl">
          <div className="mb-10 text-center">
            <p className="mb-3 text-sm font-semibold uppercase tracking-wider text-blue-600">
              Job Analysis
            </p>

            <h1 className="text-3xl font-bold tracking-tight text-slate-900 dark:text-slate-100 md:text-4xl">
              Analyze Your Job&apos;s Future
            </h1>

            <p className="mx-auto mt-4 max-w-2xl text-base leading-7 text-slate-600 dark:text-slate-300">
              Enter your job details below to explore how artificial
              intelligence may affect your daily tasks and the skills needed
              for your career.
            </p>
          </div>

          <JobForm />
        </div>
      </main>

      <Footer />
    </>
  );
}
