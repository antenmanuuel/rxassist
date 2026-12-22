"use client";

import type { Category, NearbyStore } from "@/lib/labels";
import { useNearby } from "@/lib/nearby";
import {
  describeDistance,
  directionsPath,
  mapPath,
  storesFor,
} from "@/lib/stores";

const link = "font-semibold text-accent hover:underline";

/** Links to nearby stores and their own stock pages, or what a prescription needs. */
export function WhereToGet({
  category,
  title,
  manufacturer,
  ingredients = [],
}: {
  category: Category;
  title: string;
  manufacturer: string;
  ingredients?: string[];
}) {
  const nearby = useNearby();
  const stores = nearby.step === "found" ? nearby.stores : [];
  if (category === "prescription") {
    return (
      <p className="max-w-2xl text-lg leading-relaxed">
        You need a prescription for this. A doctor, an urgent care clinic or an
        online visit can decide whether it is right for you. Then{" "}
        <ExternalLink href={mapPath("pharmacy near me")}>
          find a pharmacy near you
        </ExternalLink>{" "}
        and call to ask whether they have it.
      </p>
    );
  }
  return (
    <ul className="space-y-2 text-lg">
      {storesFor(title, manufacturer, ingredients).map(
        ({ name, stock, map }) => (
          <li key={name} className="flex flex-wrap gap-x-5">
            <span className="w-24 font-semibold">{name}</span>
            <ExternalLink href={stock}>
              Check stock<span className="sr-only"> at {name}</span>
            </ExternalLink>
            <NearestLink
              name={name}
              map={map}
              store={stores.find(({ chain }) => chain === name)}
            />
          </li>
        ),
      )}
    </ul>
  );
}

function NearestLink({
  name,
  map,
  store,
}: {
  name: string;
  map: string;
  store?: NearbyStore;
}) {
  if (!store) {
    return (
      <ExternalLink href={map}>
        Find one near you<span className="sr-only">: {name}</span>
      </ExternalLink>
    );
  }
  return (
    <ExternalLink href={directionsPath(store.address)}>
      Directions<span className="sr-only"> to {name}</span>,{" "}
      {describeDistance(store.miles)}
    </ExternalLink>
  );
}

function ExternalLink({
  href,
  children,
}: {
  href: string;
  children: React.ReactNode;
}) {
  return (
    <a href={href} target="_blank" rel="noreferrer" className={link}>
      {children}
    </a>
  );
}
