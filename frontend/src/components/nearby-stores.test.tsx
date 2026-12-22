import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { resetNearby } from "@/lib/nearby";

import { NearbyStores } from "./nearby-stores";
import { WhereToGet } from "./where-to-get";

const store = (chain: string, miles: number) => ({
  chain,
  name: chain,
  address: `${miles} Main St`,
  phone: "+1 555-0100",
  website: null,
  miles,
});
const fetchMock = vi.fn(async (...sent: [string, RequestInit]) => {
  void sent;
  return Response.json([
    store("CVS", 0.42),
    store("CVS", 1),
    store("Walmart", 6),
  ]);
});

function locate(answer: (yes: PositionCallback, no: () => void) => void) {
  vi.stubGlobal("navigator", { geolocation: { getCurrentPosition: answer } });
}

beforeEach(() => vi.stubGlobal("fetch", fetchMock));
afterEach(() => {
  resetNearby();
  vi.unstubAllGlobals();
  fetchMock.mockClear();
});

test("the location is asked for on a click and gives the closest stores", async () => {
  locate((yes) =>
    yes({ coords: { latitude: 40, longitude: -89 } } as GeolocationPosition),
  );
  render(
    <>
      <NearbyStores />
      <WhereToGet category="otc" title="Advil" manufacturer="Haleon" />
    </>,
  );
  expect(fetchMock).not.toHaveBeenCalled();

  await userEvent.click(
    screen.getByRole("button", { name: "Use my location" }),
  );

  // One card for each chain.
  expect(await screen.findByText("0.42 Main St")).toBeVisible();
  expect(screen.queryByText("1 Main St")).toBeNull();
  expect(screen.getByText("0.4 miles")).toBeVisible();
  // The product list uses the same stores, and the map where there is none.
  expect(
    screen.getByRole("link", { name: /^Directions.*CVS.*0\.4 miles$/ }),
  ).toHaveAttribute("href", expect.stringContaining("0.42%20Main%20St"));
  expect(
    screen.getByRole("link", { name: "Find one near you: Walgreens" }),
  ).toBeVisible();
  // In the body, never in the address.
  const [address, request] = fetchMock.mock.calls[0]!;
  expect(address).toBe("/api/stores");
  expect(JSON.parse(String(request.body))).toEqual({
    latitude: 40,
    longitude: -89,
  });
});

test("a refused location is explained", async () => {
  locate((_, no) => (no as (error: { code: number }) => void)({ code: 1 }));
  render(<NearbyStores />);
  await userEvent.click(
    screen.getByRole("button", { name: "Use my location" }),
  );

  expect(await screen.findByText(/didn’t share your location/)).toBeVisible();
  expect(fetchMock).not.toHaveBeenCalled();
});

test("a ZIP code works without sharing the location", async () => {
  render(<NearbyStores />);
  const button = screen.getByRole("button", { name: "Find stores" });
  expect(button).toBeDisabled();

  // Only digits are kept.
  await userEvent.type(screen.getByLabelText("ZIP code"), "60a603");
  await userEvent.click(button);

  expect(await screen.findByText("0.42 Main St")).toBeVisible();
  const [, sent] = fetchMock.mock.calls[0];
  expect(JSON.parse(String(sent.body))).toEqual({ postal_code: "60603" });
  // Another place can still be tried.
  expect(screen.getByLabelText("ZIP code")).toBeVisible();
});

test("an unknown ZIP code says so", async () => {
  fetchMock.mockResolvedValueOnce(Response.json(null));
  render(<NearbyStores />);
  await userEvent.type(screen.getByLabelText("ZIP code"), "82190");
  await userEvent.click(screen.getByRole("button", { name: "Find stores" }));

  expect(
    await screen.findByText(/No CVS, Walgreens or Walmart is known/),
  ).toBeVisible();
});
