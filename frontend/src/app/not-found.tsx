import Link from "next/link";

export default function NotFound() {
  return (
    <main className="mx-auto w-full max-w-7xl flex-1 px-5 py-12 sm:px-8 sm:py-20">
      <h1 className="text-4xl font-extrabold tracking-[-0.035em] sm:text-5xl">
        Page not found
      </h1>
      <p className="mt-4 max-w-prose text-lg">
        The address may be wrong, or that label isn’t loaded here.
      </p>
      <Link
        href="/medications"
        className="mt-5 inline-block text-lg font-semibold text-accent hover:underline"
      >
        See all medications
      </Link>
    </main>
  );
}
