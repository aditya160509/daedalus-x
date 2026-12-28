"use client";

import { usePage } from "@/lib/navigation";
import { useCallback, useEffect, useRef, useState } from "react";
import { Stat, StatRow } from "@/components/ui/stat";
import { reactionStats, recordReaction, useReactionHistory } from "@/lib/reactionHistory";
import { ReactionHistory } from "./ReactionHistory";
import { cn } from "@/lib/utils";

type Phase = "idle" | "lights" | "go" | "done" | "jump";
/** F1 five-light start: lights on one per second, out after a random hold; react with R or a click. */
export function ReactionTrainer() {
  const [phase, setPhase] = useState<Phase>("idle");
  const [lit, setLit] = useState(0);
  const [last, setLast] = useState<number | null>(null);
  const attempts = useReactionHistory();
  const [storageError, setStorageError] = useState(false);
  const phaseRef = useRef<Phase>("idle");
  const transition = useCallback((next: Phase) => {
    phaseRef.current = next;
    setPhase(next);
  }, []);
  const outAt = useRef(0);
  const timers = useRef<number[]>([]);

  const clear = useCallback(() => timers.current.splice(0).forEach(clearTimeout), []);

  const start = useCallback(() => {
    clear();
    transition("lights");
    setLast(null);
    setLit(0);
    for (let i = 1; i <= 5; i++) timers.current.push(window.setTimeout(() => setLit(i), i * 1000));
    const hold = 5000 + 200 + Math.random() * 2800;
    timers.current.push(
      window.setTimeout(() => {
        setLit(0);
        transition("go");
        outAt.current = performance.now();
      }, hold),
    );
  }, [clear, transition]);

  const react = useCallback(() => {
    const current = phaseRef.current;
    if (current === "idle" || current === "done" || current === "jump") return start();
    if (current === "lights") {
      clear();
      setLit(0);
      setLast(null);
      setStorageError(!recordReaction("false_start", null));
      return transition("jump");
    }
    const ms = Math.round(performance.now() - outAt.current);
    setLast(ms);
    transition("done");
    setStorageError(!recordReaction("reaction", ms));
  }, [clear, start, transition]);

  const { active } = usePage();
  useEffect(() => {
    if (!active) return undefined;
    const onKey = (e: KeyboardEvent) => {
      if (
        e.code !== "KeyR" ||
        e.metaKey ||
        e.ctrlKey ||
        e.altKey ||
        e.repeat ||
        (e.target as HTMLElement | null)?.closest("input,textarea,select,[contenteditable]")
      )
        return;
      e.preventDefault();
      react();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [active, react]);
  useEffect(() => {
    const pause = () => {
      if (document.hidden) {
        clear();
        setLit(0);
        transition("idle");
      }
    };
    document.addEventListener("visibilitychange", pause);
    return () => {
      clear();
      document.removeEventListener("visibilitychange", pause);
    };
  }, [clear, transition]);

  const stats = reactionStats(attempts);
  const best = stats.best;
  const avg = stats.mean === null ? null : Math.round(stats.mean);

  return (
    <div className="space-y-5">
      <button
        type="button"
        onClick={react}
        aria-label="Reaction start: press to start, press again when the lights go out"
        className="flex w-full items-center justify-center gap-3 rounded-xl bg-black/50 py-7 outline-none focus-visible:ring-2 focus-visible:ring-ring"
      >
        {[1, 2, 3, 4, 5].map((i) => (
          <span
            key={i}
            className={cn(
              "size-10 rounded-full transition-colors duration-75",
              lit >= i ? "bg-red-600" : "bg-white/8",
            )}
          />
        ))}
      </button>
      <StatRow>
        <Stat
          size="lg"
          label={phase === "lights" ? "Wait for the lights to go out" : "Your reaction"}
          value={phase === "jump" ? "Too soon" : phase === "go" ? "Go" : (last ?? "—")}
          unit={phase === "done" ? "ms" : undefined}
          tone={phase === "jump" ? "danger" : phase === "go" ? "ok" : "default"}
        />
        <Stat label="Best" value={best ?? "—"} unit={best == null ? undefined : "ms"} />
        <Stat label="Average" value={avg ?? "—"} unit={avg == null ? undefined : "ms"} />
      </StatRow>
      {storageError && (
        <p role="status" className="text-xs text-risk">
          This browser cannot save results. Export them before you leave.
        </p>
      )}
      <ReactionHistory attempts={attempts} />
    </div>
  );
}
