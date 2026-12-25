"use client";

import { useQuery } from "@tanstack/react-query";
import dynamic from "next/dynamic";
import { useState, useSyncExternalStore } from "react";
import { useTab, WorkspaceTabs } from "@/components/shell/WorkspaceTabs";
import { Skeleton } from "@/components/ui/primitives";
import { getF1Session, listF1Sessions } from "@/lib/api/f1";

const TABS = [
  { id: "car", label: "Our car" },
  { id: "laps", label: "Lap battle" },
] as const;
const FIRST_YEAR = 2023;
const loading = () => <Skeleton className="h-[70dvh]" />;
const OurCar = dynamic(() => import("@/components/f1/OurCar").then((m) => m.OurCar), {
  ssr: false,
  loading,
});
const LapBattle = dynamic(() => import("@/components/f1/LapBattle").then((m) => m.LapBattle), {
  ssr: false,
  loading,
});
const picker = "h-8 max-w-52 px-2.5 text-sm";

/** F1-grade analysis: our own car on our own track, or full laps against real ones. */
export function F1Workspace() {
  const [tab, setTab] = useTab(TABS);
  const [now] = useState(() => new Date().getFullYear());
  const [year, setYear] = useState(now);
  const [picked, setPicked] = useState<number | null>(null);
  // The race game links here with the circuit just driven: /f1/?circuit=Silverstone#laps
  const circuit = useSyncExternalStore(
    () => () => {},
    () => new URLSearchParams(window.location.search).get("circuit"),
    () => null,
  );

  const battle = tab === "laps";
  const sessions = useQuery({
    queryKey: ["f1-sessions", year],
    queryFn: () => listF1Sessions(year),
    enabled: battle,
    staleTime: 600_000,
  });
  const all = sessions.data ?? [];
  const qualifying = all.filter((s) => s.session_name === "Qualifying");
  const fallback =
    qualifying.find((s) => s.circuit_short_name === circuit) ?? qualifying[0] ?? all[0];
  const key = all.some((s) => s.session_key === picked) ? picked : fallback?.session_key;
  const session = useQuery({
    queryKey: ["f1-session", key],
    queryFn: () => getF1Session(key ?? 0),
    enabled: battle && key != null,
    staleTime: Infinity,
  });
  const error = battle ? (sessions.error ?? session.error) : null;

  return (
    <>
      <WorkspaceTabs
        title="F1 analysis"
        tabs={TABS}
        value={tab}
        onChange={setTab}
        right={
          battle && (
            <>
              <select
                aria-label="Season"
                value={year}
                onChange={(e) => {
                  setYear(Number(e.target.value));
                  setPicked(null);
                }}
                className={picker}
              >
                {Array.from({ length: now - FIRST_YEAR + 1 }, (_, i) => now - i).map((y) => (
                  <option key={y}>{y}</option>
                ))}
              </select>
              <select
                aria-label="Session"
                value={key ?? ""}
                onChange={(e) => setPicked(Number(e.target.value))}
                className={picker}
              >
                {all.map((s) => (
                  <option key={s.session_key} value={s.session_key}>
                    {s.circuit_short_name}, {s.session_name}
                  </option>
                ))}
              </select>
            </>
          )
        }
      />
      <div className="flex-1 px-3 pb-3">
        {error && (
          <p role="alert" className="pb-3 text-sm text-destructive">
            {error.message}
          </p>
        )}
        {!battle && <OurCar />}
        {battle && !session.data && !error && loading()}
        {battle && session.data && (
          <LapBattle key={session.data.session_key} session={session.data} />
        )}
      </div>
    </>
  );
}
