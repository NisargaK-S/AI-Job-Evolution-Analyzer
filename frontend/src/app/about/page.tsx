
export default function AboutPage() {
  return (
    <main className="min-h-screen bg-gray-50 px-4 py-12">
      <div className="mx-auto max-w-4xl space-y-10">

        <section className="text-center">
          <p className="text-sm font-semibold text-blue-600">
            AI JOB EVOLUTION ANALYZER
          </p>
          <h1 className="mt-3 text-4xl font-bold text-gray-900">
            About Our Project
          </h1>
          <p className="mt-4 text-lg text-gray-600">
            Understanding how Artificial Intelligence and emerging
            technologies are transforming jobs and workplace tasks.
          </p>
        </section>

        <section className="rounded-xl border bg-white p-6 shadow-sm">
          <h2 className="text-2xl font-semibold text-gray-900">
            What is this project?
          </h2>
          <p className="mt-3 leading-7 text-gray-600">
            AI Job Evolution Analyzer is a tool designed to analyze how
            artificial intelligence and automation may affect different
            occupations. It examines individual job tasks, identifies
            technology exposure, and highlights the skills that may become
            increasingly important.
          </p>
        </section>

        <section className="rounded-xl border bg-white p-6 shadow-sm">
          <h2 className="text-2xl font-semibold text-gray-900">
            What does it offer?
          </h2>
          <ul className="mt-4 list-disc space-y-3 pl-6 text-gray-600">
            <li>Analyze technology exposure across job tasks.</li>
            <li>Identify tasks that may be automated or AI-augmented.</li>
            <li>Understand existing skills and potential skill gaps.</li>
            <li>Explore related career opportunities.</li>
            <li>Discover learning resources for skill development.</li>
          </ul>
        </section>

        <section className="rounded-xl border bg-white p-6 shadow-sm">
          <h2 className="text-2xl font-semibold text-gray-900">
            Our Goal
          </h2>
          <p className="mt-3 leading-7 text-gray-600">
            Our goal is to help individuals understand changing job
            requirements, prepare for future workplace demands, and make
            informed career development decisions.
          </p>
        </section>

        <section className="rounded-xl border border-blue-200 bg-blue-50 p-6">
          <h2 className="text-xl font-semibold text-blue-900">
            Important Disclaimer
          </h2>
          <p className="mt-2 leading-7 text-blue-800">
            Technology exposure scores are estimates, not predictions of
            job loss. Actual outcomes depend on industry changes,
            workplace adoption, human judgment, and other factors.
          </p>
        </section>

      </div>
    </main>
  );
}
