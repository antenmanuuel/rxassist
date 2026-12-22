import { expect, test, vi } from "vitest";

const { post } = vi.hoisted(() => ({ post: vi.fn() }));
vi.mock("@/lib/api/client", () => ({ api: { POST: post } }));

import { POST } from "./route";

const send = (body: string, type = "application/json") =>
  POST(
    new Request("http://localhost/api/tools", {
      method: "POST",
      headers: { "Content-Type": type },
      body,
    }),
  );

test("refuses other websites and requests without a tool", async () => {
  expect((await send('{"name":"a","arguments":{}}', "text/plain")).status).toBe(
    415,
  );
  expect((await send('{"name":"a"}')).status).toBe(400);
  expect(post).not.toHaveBeenCalled();
});

test("passes on the reply without storing it, or says it is unavailable", async () => {
  const reply = { is_error: false, text: "ok", data: {} };
  post.mockResolvedValue({ data: reply, response: new Response() });
  const response = await send('{"name":"a","arguments":{"b":1}}');
  expect(await response.json()).toEqual(reply);
  expect(response.headers.get("cache-control")).toBe("no-store");

  post.mockRejectedValue(new Error("offline"));
  expect((await send('{"name":"a","arguments":{}}')).status).toBe(503);
});
