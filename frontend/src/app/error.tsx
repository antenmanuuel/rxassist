"use client";

export default function ErrorPage({ retry }: { retry: () => void }) {
  return (
    <main className="mx-auto w-full max-w-7xl flex-1 px-5 py-12 sm:px-8 sm:py-20">
      <h1 className="text-4xl font-extrabold tracking-[-0.035em] sm:text-5xl">
        This page couldn’t be loaded
      </h1>
      <p className="mt-4 max-w-prose text-lg">
        The RxAssist API may be down. The system status page shows what is
        running.
      </p>
      <button
        type="button"
        onClick={retry}
        className="mt-5 cursor-pointer text-lg font-semibold text-accent hover:underline"
      >
        Try again
      </button>
    </main>
  );
}
