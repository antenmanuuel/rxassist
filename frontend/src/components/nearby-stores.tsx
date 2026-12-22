"use client";

import { useEffect, useId, useState } from "react";

import type { NearbyStore } from "@/lib/labels";
import {
  findNearby,
  findNearbyIfAllowed,
  findNearbyZip,
  useNearby,
} from "@/lib/nearby";
import { describeDistance, directionsPath } from "@/lib/stores";

/** Asks for the location once and lists the closest store of each chain. */
export function NearbyStores({ pharmacies = false }: { pharmacies?: boolean }) {
  const nearby = useNearby();
  useEffect(() => void findNearbyIfAllowed(), []);

  const busy = nearby.step === "locating";
  return (
    <div className="grid gap-6">
      <div>
        <div className="flex flex-wrap items-center gap-x-4 gap-y-3">
          <button
            type="button"
            onClick={() => void findNearby()}
            disabled={busy}
            className="cursor-pointer rounded-full bg-accent px-6 py-3 font-semibold text-on-accent active:scale-[0.98] disabled:cursor-default disabled:opacity-70"
          >
            {busy ? "Finding stores…" : "Use my location"}
          </button>
          <span className="text-muted">or</span>
          <ZipForm disabled={busy} />
        </div>
        <p role="status" className="mt-3 max-w-xl text-muted">
          {{
            denied:
              "Your browser didn’t share your location. Enter a ZIP code instead, or allow location for this site in the browser’s settings.",
            failed:
              "The stores could not be found. Try again, or use the map links.",
            unknown:
              "No CVS, Walgreens or Walmart is known in or near that ZIP code. Check it, or try a nearby one.",
          }[nearby.step as string] ??
            "Finds the closest stores. Your location or ZIP code is used once and not saved."}
        </p>
      </div>
      {nearby.step === "found" && (
        <StoreList stores={nearby.stores} pharmacies={pharmacies} />
      )}
    </div>
  );
}

function StoreList({
  stores: all,
  pharmacies,
}: {
  stores: NearbyStore[];
  pharmacies: boolean;
}) {
  // The source does not say which Walmart stores have a pharmacy.
  const stores = all.filter(({ chain }) => !pharmacies || chain !== "Walmart");
  const shown = pharmacies ? stores.slice(0, 3) : closestOfEach(stores);
  if (shown.length === 0) {
    return (
      <p className="text-lg">
        No CVS, Walgreens or Walmart within 50 miles of that place.
      </p>
    );
  }
  return (
    <ul className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
      {shown.map((store) => (
        <li
          key={`${store.name} ${store.address}`}
          className="rounded-3xl bg-soft p-6"
        >
          <StoreCard store={store} />
        </li>
      ))}
    </ul>
  );
}

function ZipForm({ disabled }: { disabled: boolean }) {
  const id = useId();
  const [code, setCode] = useState("");
  return (
    <form
      className="flex items-center gap-2"
      onSubmit={(event) => {
        event.preventDefault();
        void findNearbyZip(code);
      }}
    >
      <label htmlFor={id} className="sr-only">
        ZIP code
      </label>
      <input
        id={id}
        value={code}
        onChange={(event) =>
          setCode(event.target.value.replace(/\D/g, "").slice(0, 5))
        }
        inputMode="numeric"
        autoComplete="postal-code"
        placeholder="ZIP code"
        pattern="[0-9]{5}"
        required
        className="w-32 rounded-full border border-line bg-white px-5 py-3 text-ink placeholder:text-muted focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
      />
      <button
        type="submit"
        disabled={disabled || code.length !== 5}
        className="cursor-pointer rounded-full border border-line bg-white px-5 py-3 font-semibold text-ink hover:border-accent disabled:cursor-default disabled:opacity-60"
      >
        Find stores
      </button>
    </form>
  );
}

const closestOfEach = (stores: NearbyStore[]) =>
  stores.filter(
    (store, index) =>
      stores.findIndex(({ chain }) => chain === store.chain) === index,
  );

export function StoreCard({ store }: { store: NearbyStore }) {
  const link = "font-semibold text-accent hover:underline";
  return (
    <>
      <p className="flex flex-wrap items-baseline justify-between gap-x-3">
        <span className="text-xl font-extrabold tracking-[-0.02em]">
          {store.name}
        </span>
        <span className="font-semibold">{describeDistance(store.miles)}</span>
      </p>
      <p className="mt-1 text-lg">{store.address}</p>
      <p className="mt-3 flex flex-wrap gap-x-5 gap-y-1 text-lg">
        <a
          href={directionsPath(store.address)}
          target="_blank"
          rel="noreferrer"
          className={link}
        >
          Directions
        </a>
        {store.phone && (
          <a
            href={`tel:${store.phone.replace(/[^+\d]/g, "")}`}
            className={link}
          >
            Call
          </a>
        )}
        {store.website && (
          <a
            href={store.website}
            target="_blank"
            rel="noreferrer"
            className={link}
          >
            Store hours
          </a>
        )}
      </p>
    </>
  );
}
