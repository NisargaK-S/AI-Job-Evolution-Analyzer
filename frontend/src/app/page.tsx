
import Link from "next/link";
import { Navbar } from "@/components/layout/Navbar";
import { Footer } from "@/components/layout/Footer";

const HOW_IT_WORKS_STEPS = [
  {
    title: "Enter your job",
    description:
      "Tell us your job title. You can also add a description and your skills.",
  },
  {
    title: "We analyze the tasks",
    description:
      "Your role is matched to an occupation and broken down into tasks, each with an AI exposure estimate.",
  },
  {
    title: "Review your results",
    description:
      "See the overall estimate, task breakdown, skill gaps, learning resources and related careers.",
  },
];

export default function Home() {
  return (
    <div className="min-h-screen bg-[#f8fafc] text-slate-900 dark:bg-slate-950 dark:text-slate-100">
      <Navbar />

      <main>
        <section
          id="home"
          className="mx-auto flex max-w-6xl flex-col items-center px-6 py-20 text-center md:py-28"
        >
          <div className="mb-6 rounded-full border border-blue-100 bg-blue-50 px-4 py-2 text-sm font-medium text-blue-700 dark:border-blue-900 dark:bg-blue-950 dark:text-blue-300">
            Understand how AI is changing the workplace
          </div>

          <h1 className="max-w-4xl text-4xl font-bold leading-tight tracking-tight md:text-6xl">
            Discover How AI Is
            <span className="text-blue-600"> Transforming </span>
            Your Career
          </h1>

          <p className="mt-6 max-w-2xl text-base leading-8 text-slate-600 dark:text-slate-300 md:text-lg">
            Explore how artificial intelligence may affect your job role,
            understand which tasks are changing, identify skill gaps, and
            discover opportunities to prepare for the future.
          </p>

          <Link
            href="/analyze"
            className="mt-9 rounded-lg bg-blue-600 px-8 py-3.5 font-semibold text-white shadow-lg shadow-blue-200 transition hover:-translate-y-1 hover:bg-blue-700 focus:outline-none focus-visible:ring-2 focus-visible:ring-blue-500 focus-visible:ring-offset-2"
          >
            Analyze Your Job →
          </Link>
        </section>

        <section className="mx-auto grid max-w-6xl gap-6 px-6 pb-16 md:grid-cols-3">
          <div className="rounded-2xl border border-slate-200 bg-white p-7 shadow-sm dark:border-slate-800 dark:bg-slate-900">
            <div className="mb-4 text-3xl">📊</div>
            <h2 className="text-lg font-bold">AI Exposure Analysis</h2>
            <p className="mt-3 text-sm leading-7 text-slate-600 dark:text-slate-300">
              Understand how AI may influence different responsibilities
              within your job role.
            </p>
          </div>

          <div className="rounded-2xl border border-slate-200 bg-white p-7 shadow-sm dark:border-slate-800 dark:bg-slate-900">
            <div className="mb-4 text-3xl">🎯</div>
            <h2 className="text-lg font-bold">Identify Skill Gaps</h2>
            <p className="mt-3 text-sm leading-7 text-slate-600 dark:text-slate-300">
              Discover skills that could help you adapt to changing
              workplace requirements.
            </p>
          </div>

          <div className="rounded-2xl border border-slate-200 bg-white p-7 shadow-sm dark:border-slate-800 dark:bg-slate-900">
            <div className="mb-4 text-3xl">🚀</div>
            <h2 className="text-lg font-bold">Explore Future Careers</h2>
            <p className="mt-3 text-sm leading-7 text-slate-600 dark:text-slate-300">
              Explore related career opportunities and learning resources.
            </p>
          </div>
        </section>

        <section
          id="how-it-works"
          aria-labelledby="how-it-works-heading"
          className="bg-white px-6 py-16 dark:bg-slate-900"
        >
          <div className="mx-auto max-w-6xl">
            <h2
              id="how-it-works-heading"
              className="text-center text-3xl font-bold tracking-tight md:text-4xl"
            >
              How It Works
            </h2>

            <ol className="mt-10 grid gap-6 md:grid-cols-3">
              {HOW_IT_WORKS_STEPS.map((step, index) => (
                <li
                  key={step.title}
                  className="rounded-2xl border border-slate-200 bg-slate-50 p-7 dark:border-slate-800 dark:bg-slate-950"
                >
                  <div
                    aria-hidden="true"
                    className="mb-4 flex h-10 w-10 items-center justify-center rounded-full bg-blue-600 text-sm font-bold text-white"
                  >
                    {index + 1}
                  </div>
                  <h3 className="text-lg font-bold">
                    <span className="sr-only">Step {index + 1}: </span>
                    {step.title}
                  </h3>
                  <p className="mt-3 text-sm leading-7 text-slate-600 dark:text-slate-300">
                    {step.description}
                  </p>
                </li>
              ))}
            </ol>
          </div>
        </section>

        <section className="px-6 py-12">
          <div
            role="note"
            className="mx-auto max-w-3xl rounded-2xl border border-amber-200 bg-amber-50 p-6 text-center dark:border-amber-900 dark:bg-amber-950"
          >
            <h2 className="text-base font-bold text-amber-900 dark:text-amber-200">
              An estimate, not a prediction
            </h2>
            <p className="mt-2 text-sm leading-7 text-amber-900 dark:text-amber-200">
              Results are AI exposure estimates. They describe how much of a
              job&apos;s tasks AI could affect. They are not predictions of job
              loss, and they do not say that any job will disappear or be
              replaced.
            </p>
          </div>
        </section>

        <section
          id="about"
          className="bg-slate-50 px-6 py-12 text-center dark:bg-slate-900"
        >
          <h2 className="text-xl font-bold">About This Project</h2>
          <p className="mx-auto mt-3 max-w-2xl text-sm leading-7 text-slate-600 dark:text-slate-300">
            AI Job Evolution Analyzer helps people understand how artificial
            intelligence may reshape job tasks, skills, and career
            opportunities.
          </p>
        </section>
      </main>

      <Footer />
    </div>
  );
}
