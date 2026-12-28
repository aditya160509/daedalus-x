/** Typed client for the Daedalus X API (proxied at /api by next.config.ts). */

import { z } from "zod";
import { savedAnswer } from "./answers";

export const Provenance = z.enum(["measured", "simulated", "predicted", "estimated", "synthetic"]);
export type Provenance = z.infer<typeof Provenance>;

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
    readonly detail?: unknown,
  ) {
    super(message);
  }
}

export async function request<T>(
  path: string,
  schema: z.ZodType<T>,
  init?: RequestInit,
): Promise<T> {
  const { method = "GET", body: sent = "" } = init ?? {};
  if (typeof sent === "string") {
    const saved = schema.safeParse(await savedAnswer(method, path, sent));
    if (saved.success) return saved.data;
  }
  let res: Response;
  try {
    const headers = new Headers(init?.headers);
    if (!headers.has("content-type") && !(init?.body instanceof FormData)) {
      headers.set("content-type", "application/json");
    }
    res = await fetch(`/api${path}`, { ...init, headers });
  } catch {
    throw new ApiError("API unreachable — start it with `uv run daedalus-api`", 0);
  }
  const body: unknown = await res.json().catch(() => undefined);
  if (!res.ok) {
    throw new ApiError(formatDetail(body) ?? `Request failed (${res.status})`, res.status, body);
  }
  const parsed = schema.safeParse(body);
  if (!parsed.success) {
    throw new ApiError(`Response did not match contract: ${parsed.error.message}`, res.status);
  }
  return parsed.data;
}

function formatDetail(body: unknown): string | undefined {
  const detail =
    typeof body === "object" && body !== null && "detail" in body ? body.detail : undefined;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    return detail
      .map(
        (d: { loc?: unknown[]; msg?: string }) => `${(d.loc ?? []).slice(1).join(".")}: ${d.msg}`,
      )
      .join("; ");
  }
  return undefined;
}

const Health = z.object({ status: z.literal("ok") });

export const getHealth = () => request("/v1/health", Health);
