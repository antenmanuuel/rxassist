import { render, screen } from "@testing-library/react";
import { expect, test } from "vitest";

import { StatusList } from "./status-list";

const cache = { hits: 3, misses: 1 };

test("shows a working system without instructions", () => {
  render(
    <StatusList
      status={{ api: "running", database: "ok", wordSearch: true, cache }}
    />,
  );

  expect(screen.getByText("Running")).toBeVisible();
  expect(screen.getAllByText("Connected")).toHaveLength(3);
  expect(screen.queryByText(/check again/)).not.toBeInTheDocument();
  expect(screen.getByText(/^3 of 4 searches/)).toBeVisible();
});

test("explains how to fix an unreachable database", () => {
  render(
    <StatusList
      status={{
        api: "running",
        database: "unreachable",
        wordSearch: true,
        cache,
      }}
    />,
  );

  expect(screen.getByText("Not reachable")).toBeVisible();
  expect(screen.getByText(/docker compose up -d/)).toBeVisible();
});

test("does not guess the database state when the API is down", () => {
  render(<StatusList status={{ api: "unavailable" }} />);

  expect(screen.getByText("Not responding")).toBeVisible();
  expect(screen.getByText("Unknown until the API responds")).toBeVisible();
});

test("explains that search still works without OpenSearch", () => {
  render(
    <StatusList
      status={{ api: "running", database: "ok", wordSearch: false, cache }}
    />,
  );

  expect(screen.getByText(/Search still works/)).toBeVisible();
});

test("explains that everything works without Redis", () => {
  render(
    <StatusList
      status={{ api: "running", database: "ok", wordSearch: true, cache: null }}
    />,
  );

  expect(screen.getByText("Not connected")).toBeVisible();
  expect(screen.getByText(/Everything still works/)).toBeVisible();
});
