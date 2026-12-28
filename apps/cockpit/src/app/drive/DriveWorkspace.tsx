"use client";

import { ArrowsOut } from "@phosphor-icons/react";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { PageBar } from "@/components/shell/WorkspaceTabs";
import { lapTime } from "@/components/f1/format";
import { Button, buttonVariants } from "@/components/ui/button";
import { drivenLaps } from "@/lib/api/f1";
import { usePage } from "@/lib/navigation";
import { useHydrated } from "@/lib/useHydrated";

/** The race game (apps/race, built into public/race-game), in a frame of its own kept open and asleep behind other pages. */
export function DriveWorkspace() {
  const frame = useRef<HTMLIFrameElement>(null);
  const [last, setLast] = useState<number | null>(null);
  // /drive/?circuit=monza goes straight to a flying start there. The prerendered page has no address yet.
  const { active, query } = usePage();
  // A link with a circuit starts that race; coming back without one keeps the race that is open.
  const [asked, setAsked] = useState(query);
  if (query && query !== asked) setAsked(query);
  const src = useHydrated() ? `/race-game/index.html${asked}` : null;
  useEffect(() => {
    const game = frame.current;
    game?.contentWindow?.postMessage(
      { type: "garuda:shown", shown: active },
      window.location.origin,
    );
    if (active) game?.focus();
  }, [active]);
  useEffect(() => {
    const onMessage = (event: MessageEvent) => {
      if (event.origin !== window.location.origin || event.source !== frame.current?.contentWindow)
        return;
      const data: unknown = event.data;
      if (
        typeof data === "object" &&
        data !== null &&
        "type" in data &&
        data.type === "veloira:lap"
      )
        setLast(drivenLaps()[0]?.lapTime ?? null);
    };
    window.addEventListener("message", onMessage);
    return () => window.removeEventListener("message", onMessage);
  }, []);
  return (
    <>
      <PageBar
        title="Drive"
        right={
          <>
            {last != null && (
              <Link
                href="/f1/#laps"
                className={buttonVariants({ size: "sm", variant: "secondary" })}
              >
                Compare your {lapTime(last)} with the real pole lap
              </Link>
            )}
            <Button
              size="sm"
              variant="secondary"
              onClick={() => void frame.current?.requestFullscreen()}
            >
              <ArrowsOut /> Full screen
            </Button>
          </>
        }
      />
      <div className="flex-1 px-3 pb-3">
        <iframe
          ref={frame}
          src={src ?? undefined}
          title="Race game"
          allow="fullscreen; gamepad; autoplay"
          onLoad={() => frame.current?.focus()}
          className="h-[calc(100dvh-var(--bar)-1rem)] min-h-[480px] w-full rounded-panel border-0 bg-black"
        />
      </div>
    </>
  );
}
