/** The public web copy: everything can be explored, nothing can be started or saved. */
export const HOSTED = process.env.NEXT_PUBLIC_HOSTED === "1";

/** How often to ask again for something a running engine may change. The web copy never changes. */
export const pollMs = (ms: number) => (HOSTED ? false : ms);
