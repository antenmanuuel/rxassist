"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import type { Suggestions } from "@/lib/labels";
import { mapPath } from "@/lib/stores";

import { nameIngredients } from "@/lib/format";
import { NearbyStores } from "./nearby-stores";
import { SectionText } from "./section-text";
import { WhereToGet } from "./where-to-get";

type Option = Suggestions["options"][number];

/**
 * Products for a symptom, above the usual results. In an emergency it replaces them.
 * If the check fails, the usual results still show.
 */
export function SymptomHelp({
  question,
  assistant,
  children,
}: {
  question: string;
  assistant: React.ReactNode;
  children: React.ReactNode;
}) {
  const [found, setFound] = useState<Suggestions | "failed" | null>(null);
  const [more, setMore] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    async function load() {
      let result: Suggestions | "failed" = "failed";
      try {
        const response = await fetch("/api/suggestions", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ question }),
          signal: controller.signal,
        });
        if (response.ok) result = await response.json();
      } catch {
        // The usual results show below.
      }
      if (!controller.signal.aborted) setFound(result);
    }
    void load();
    return () => controller.abort();
  }, [question]);

  // Wait, so that an emergency message never appears after something else.
  if (!found) return null;
  if (found === "failed" || found.need === "nothing") {
    return (
      <>
        {assistant}
        {children}
      </>
    );
  }
  if (found.need === "emergency") {
    return (
      <Alert title="This may need help right now">
        <p>
          Call <Phone number="911" /> or go to the nearest{" "}
          <a
            href={mapPath("emergency room near me")}
            target="_blank"
            rel="noreferrer"
            className="font-semibold underline"
          >
            emergency room
          </a>
          . Don’t wait to try a medicine first.
        </p>
        <p>
          If someone took too much of something, Poison Control is free at{" "}
          <Phone number="1-800-222-1222" />, day and night.
        </p>
      </Alert>
    );
  }
  if (found.need === "crisis") {
    return (
      <Alert title="You don’t have to handle this alone">
        <p>
          Call or text <Phone number="988" /> to talk with someone now. It’s
          free, private and open day and night. If you are in danger, call{" "}
          <Phone number="911" />.
        </p>
      </Alert>
    );
  }
  if (found.need === "which_medicine") return <WhichMedicine />;
  const symptoms = new Intl.ListFormat("en").format(found.symptoms);
  return (
    <>
      {found.need === "ask_first" && (
        <section className="mt-12 max-w-3xl rounded-3xl bg-topic-warnings p-6 text-topic-ink sm:p-8">
          <h2 className="text-3xl font-extrabold tracking-[-0.03em]">
            Ask a pharmacist or doctor first
          </h2>
          <p className="mt-3 text-lg leading-relaxed">
            Common products for {symptoms} may not be safe for a child, during
            pregnancy, with other medicines or with some health conditions, so
            none are listed here. Pharmacists answer questions for free, without
            an appointment.
          </p>
        </section>
      )}
      {found.need === "ask_first" && (
        <section className="mt-8">
          <h2 className="mb-4 text-2xl font-extrabold tracking-[-0.02em]">
            Pharmacies near you
          </h2>
          <NearbyStores pharmacies />
        </section>
      )}
      {found.need === "options" && (
        <Options
          symptoms={symptoms}
          options={found.options}
          signs={found.danger_signs}
          assistant={assistant}
        />
      )}
      {/* Passages about a symptom are often side effects of unrelated medicines. */}
      {found.need === "options" && !more ? (
        <button
          type="button"
          onClick={() => setMore(true)}
          className="mt-8 cursor-pointer rounded-full bg-soft px-6 py-3 font-semibold hover:bg-tint"
        >
          Search all labels for these words
        </button>
      ) : (
        children
      )}
    </>
  );
}

/** Instead of results, because they would mix the limits of several medicines. */
export function WhichMedicine() {
  return (
    <section
      role="status"
      className="mt-12 max-w-3xl rounded-3xl bg-topic-dosing p-6 text-topic-ink sm:p-8"
    >
      <h2 className="text-3xl font-extrabold tracking-[-0.03em]">
        Which medicine?
      </h2>
      <p className="mt-3 text-lg leading-relaxed">
        The amount is different for each one. Add the name from the package,
        such as “How many Advil can I take in a day?”
      </p>
      <p className="mt-3 text-lg leading-relaxed">
        If you already added a name, check the spelling. We may also not have
        its label. A pharmacist can tell you for free.
      </p>
    </section>
  );
}

function Options({
  symptoms,
  options,
  signs,
  assistant,
}: {
  symptoms: string;
  options: Option[];
  signs: Suggestions["danger_signs"];
  assistant: React.ReactNode;
}) {
  return (
    <section className="mt-12">
      <h2 className="max-w-3xl text-3xl font-extrabold tracking-[-0.03em] sm:text-4xl">
        Sold without a prescription for {symptoms}
      </h2>
      <div className="mt-5 max-w-3xl rounded-3xl bg-topic-warnings p-6 text-lg leading-relaxed text-topic-ink">
        <p>
          <strong>
            Talk to a doctor or pharmacist before you take any of these,
          </strong>{" "}
          above all if you take other medicines, have a health condition, are
          pregnant, or it’s for a child. Get help if it is severe, sudden or
          doesn’t go away.
        </p>
      </div>
      <DangerSigns signs={signs} />
      {assistant}
      <h3 className="mt-12 mb-4 text-2xl font-extrabold tracking-[-0.02em] sm:text-3xl">
        Stores near you
      </h3>
      <NearbyStores />
      <h3 className="mt-12 text-2xl font-extrabold tracking-[-0.02em] sm:text-3xl">
        Products
      </h3>
      <p className="mt-2 max-w-3xl text-lg leading-relaxed text-muted">
        Their labels name this use. They are in alphabetical order, simpler
        products first, and none is recommended over another.
      </p>
      <ul className="mt-6 divide-y divide-line border-y border-line">
        {options.map((option) => (
          <li key={option.ingredients.join()}>
            <OptionDetails option={option} />
          </li>
        ))}
      </ul>
      <p className="mt-5 max-w-3xl text-muted">
        Stores don’t share their stock with this site. “Check stock” opens the
        store’s own website, where you pick a store and see what it has.
      </p>
    </section>
  );
}

/** Copied from the labels by code, so that they show even if a summary leaves them out. */
function DangerSigns({ signs }: { signs: Suggestions["danger_signs"] }) {
  if (signs.length === 0) return null;
  const urgent = signs.some(({ text }) => /chest|breath/i.test(text));
  return (
    <div className="mt-4 max-w-3xl rounded-3xl border-2 border-problem p-6 text-lg leading-relaxed">
      <h3 className="text-xl font-extrabold tracking-[-0.02em] text-problem">
        See a doctor first if you have any of these
      </h3>
      <ul className="mt-3 list-disc space-y-1 pl-6">
        {signs.map((sign) => (
          <li key={sign.text}>
            <span className="font-source">{sign.text}</span>{" "}
            <Link
              href={`/labels/${sign.set_id}?version=${sign.version}#section-${sign.section_position}`}
              className="text-base whitespace-nowrap text-accent hover:underline"
            >
              {sign.label_title}
            </Link>
          </li>
        ))}
      </ul>
      {urgent && (
        <p className="mt-4 font-semibold">
          Chest pain or trouble breathing can be an emergency. Call{" "}
          <Phone number="911" />.
        </p>
      )}
    </div>
  );
}

function OptionDetails({ option }: { option: Option }) {
  const [source] = option.products;
  if (!source) return null;
  return (
    <details className="group py-6">
      <summary className="flex cursor-pointer list-none items-start justify-between gap-6 [&::-webkit-details-marker]:hidden">
        <span>
          <span className="block text-2xl font-extrabold tracking-[-0.02em]">
            {nameIngredients(option.ingredients)}
          </span>
          <span className="mt-1 block text-lg text-muted">
            {[...new Set(option.products.map(({ title }) => title))].join(", ")}
          </span>
        </span>
        <span
          aria-hidden
          className="grid size-10 shrink-0 place-items-center rounded-full bg-soft text-2xl leading-none font-semibold transition-transform group-open:rotate-45"
        >
          +
        </span>
      </summary>
      <div className="mt-6 grid gap-x-12 gap-y-8 lg:grid-cols-2">
        <div>
          <p className="text-muted">From the {source.title} label</p>
          <LabelText title="Uses" text={option.uses} />
          <LabelText title="Warnings" text={option.warnings} />
          <LabelText title="Do not use" text={option.do_not_use} />
          <LabelText
            title="Ask a doctor before use if you have"
            text={option.ask_before_use}
          />
          <p className="mt-5 text-lg">
            <Link
              href={`/labels/${source.set_id}?version=${source.version}`}
              className="font-semibold text-accent hover:underline"
            >
              Read all warnings and directions
            </Link>
          </p>
        </div>
        <div>
          <h3 className="text-xl font-bold">Where to get it</h3>
          <ul className="mt-4 space-y-6">
            {option.products.map((product) => (
              <li key={product.set_id}>
                <p className="mb-2 text-lg">
                  <Link
                    href={`/labels/${product.set_id}`}
                    className="font-semibold hover:underline"
                  >
                    {product.title}
                  </Link>{" "}
                  <span className="text-muted">{product.manufacturer}</span>
                </p>
                <WhereToGet
                  category="otc"
                  title={product.title}
                  manufacturer={product.manufacturer}
                  ingredients={option.ingredients}
                />
              </li>
            ))}
          </ul>
        </div>
      </div>
    </details>
  );
}

function LabelText({ title, text }: { title: string; text: string | null }) {
  if (!text) return null;
  return (
    <div className="mt-5">
      <h3 className="text-xl font-bold">{title}</h3>
      <blockquote className="font-source">
        <SectionText text={text} />
      </blockquote>
    </div>
  );
}

function Alert({
  title,
  children,
}: {
  title: string;
  children: React.ReactNode;
}) {
  return (
    <section
      role="alert"
      className="mt-12 max-w-3xl rounded-3xl bg-problem p-6 text-xl leading-relaxed text-white sm:p-10"
    >
      <h2 className="text-3xl font-extrabold tracking-[-0.03em] sm:text-4xl">
        {title}
      </h2>
      <div className="mt-4 space-y-4">{children}</div>
    </section>
  );
}

function Phone({ number }: { number: string }) {
  return (
    <a
      href={`tel:${number.replaceAll("-", "")}`}
      className="font-bold whitespace-nowrap underline"
    >
      {number}
    </a>
  );
}
