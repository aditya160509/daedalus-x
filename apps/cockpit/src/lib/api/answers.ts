/**
 * Answers worked out when the web copy was built (scripts/site.py), one file for every question the
 * pages ask when they open. Its server sleeps between visits; a file does not.
 */
import { HOSTED } from "@/lib/hosted";

export const ANSWERS_URL = `/hosted/answers.json?v=${process.env.NEXT_PUBLIC_BUILD}`;

/** A large answer is a file of its own, and its address stands in its place. */
const LARGE = "/hosted/answers/";

type Answers = Readonly<Record<string, unknown>>;
let file: Promise<Answers> | null = null;

/** The saved answer to exactly this question, or undefined when the server must be asked. */
export async function savedAnswer(method: string, path: string, body: string): Promise<unknown> {
  if (!HOSTED) return undefined;
  file ??= fetch(ANSWERS_URL)
    .then((r): Promise<Answers> | Answers => (r.ok ? r.json() : {}))
    .catch(() => ({}));
  const answer = (await file)[`${method} ${path} ${body}`];
  if (typeof answer !== "string" || !answer.startsWith(LARGE)) return answer;
  return fetch(answer)
    .then((r): unknown => (r.ok ? r.json() : undefined))
    .catch(() => undefined);
}
