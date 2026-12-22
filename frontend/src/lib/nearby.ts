"use client";

import { useSyncExternalStore } from "react";

import type { NearbyStore } from "./labels";

export type Nearby =
  | { step: "idle" | "locating" | "denied" | "failed" | "unknown" }
  | { step: "found"; stores: NearbyStore[] };

// Shared by every list of stores on the page, and gone when the tab closes. The location
// itself is never kept.
let current: Nearby = { step: "idle" };
const listeners = new Set<() => void>();

function set(next: Nearby) {
  current = next;
  listeners.forEach((listener) => listener());
}

function subscribe(listener: () => void) {
  listeners.add(listener);
  return () => void listeners.delete(listener);
}

const idle: Nearby = { step: "idle" };

export const useNearby = () =>
  useSyncExternalStore(
    subscribe,
    () => current,
    () => idle,
  );

/** Asks the browser for the location, which asks the reader the first time. */
export async function findNearby(): Promise<void> {
  if (current.step === "locating") return;
  set({ step: "locating" });
  try {
    const { coords } = await new Promise<GeolocationPosition>(
      (resolve, reject) =>
        navigator.geolocation.getCurrentPosition(resolve, reject, {
          timeout: 15_000,
          maximumAge: 5 * 60_000,
        }),
    );
    await fetchStores({
      latitude: coords.latitude,
      longitude: coords.longitude,
    });
  } catch (error) {
    // 1 means that the reader or the browser said no.
    const denied = (error as { code?: number }).code === 1;
    set({ step: denied ? "denied" : "failed" });
  }
}

async function fetchStores(place: object): Promise<void> {
  const response = await fetch("/api/stores", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(place),
  });
  if (!response.ok) throw new Error("Stores are unavailable");
  const stores: NearbyStore[] | null = await response.json();
  set(stores ? { step: "found", stores } : { step: "unknown" });
}

/** For readers who would rather not share their location. */
export async function findNearbyZip(postalCode: string): Promise<void> {
  if (current.step === "locating") return;
  set({ step: "locating" });
  try {
    await fetchStores({ postal_code: postalCode });
  } catch {
    set({ step: "failed" });
  }
}

/** Without a question, if the reader allowed it before. */
export async function findNearbyIfAllowed(): Promise<void> {
  if (current.step !== "idle" || !navigator.permissions) return;
  try {
    const { state } = await navigator.permissions.query({
      name: "geolocation",
    });
    if (state === "granted" && current.step === "idle") await findNearby();
  } catch {
    // Some browsers cannot tell. The button still works.
  }
}

/** For tests. */
export const resetNearby = () => set({ step: "idle" });
