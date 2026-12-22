import { expect, test, vi } from "vitest";

const { post } = vi.hoisted(() => ({ post: vi.fn() }));
vi.mock("@/lib/api/client", () => ({ api: { POST: post } }));

import { POST } from "./route";

const send = (body: string, type: string) =>
  POST(
    new Request("http://localhost/api/assistant", {
      method: "POST",
      headers: { "Content-Type": type },
      body,
    }),
  );

test("a form on another website cannot cause a paid answer", async () => {
  const response = await send('{"question":"rash?"}', "text/plain");
  expect(response.status).toBe(415);
  expect(post).not.toHaveBeenCalled();
});

test("passes the stream on without storing it", async () => {
  post.mockResolvedValue({
    data: new Response("data: {}\n\n").body,
    response: new Response(),
  });
  const response = await send('{"question":"rash?"}', "application/json");
  expect(await response.text()).toBe("data: {}\n\n");
  expect(response.headers.get("cache-control")).toBe("no-store");
});

test("reports an API that cannot be reached", async () => {
  post.mockRejectedValue(new Error("offline"));
  const response = await send('{"question":"rash?"}', "application/json");
  expect(response.status).toBe(503);
});
