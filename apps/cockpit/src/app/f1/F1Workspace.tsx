"use client";

import { useQuery } from "@tanstack/react-query";
import dynamic from "next/dynamic";
import { useEffect, useState } from "react";
import { useTab, WorkspaceTabs } from "@/components/shell/WorkspaceTabs";
import { Skeleton } from "@/components/ui/primitives";
import { getF1Session, listF1Sessions } from "@/lib/api/f1";

const TABS = [
  { id: "laps", label: "Lap battle" },
  { id: "race", label: "Race story" },
] as const;
const FIRST_YEAR = 2023;
const loading = () => <Skeleton className="h-[70dvh]" />;
const LapBattle = dynamic(() => import("@/components/f1/LapBattle").then((m) => m.LapBattle), {
  ssr: false,
  loading,
});
const RaceStory = dynamic(() => import("@/components/f1/RaceStory").then((m) => m.RaceStory), {
  ssr: false,
  loading,
});
const picker = "h-8 max-w-52 px-2.5 text-sm";

/** Real Formula 1 sessions, analysed lap against lap and race by race. */
export function F1Workspace() {
  const [tab, setTab] = useTab(TABS);
  const [now] = useState(() => new Date().getFullYear());
  const [year, setYear] = useState(now);
  const [picked, setPicked] = useState<number | null>(null);
  // The race game links here with the circuit just driven: /f1?circuit=Silverstone#laps
  const [circuit, setCircuit] = useState<string | null>(null);
  useEffect(() => setCircuit(new URLSearchParams(window.location.search).get("circuit")), []);

  const sessions = useQuery({
    queryKey: ["f1-sessions", year],
    queryFn: () => listF1Sessions(year),
    staleTime: 600_000,
  });
  const wanted = (sessions.data ?? []).filter((s) =>
    tab === "race" ? s.session_type === "Race" : true,
  );
  const fallback =
    (circuit &&
      wanted.find((s) => s.circuit_short_name === circuit && s.session_name === "Qualifying")) ||
    wanted.find((s) => s.session_name === (tab === "race" ? "Race" : "Qualifying")) ||
    wanted[0];
  const key = wanted.some((s) => s.session_key === picked) ? picked : fallback?.session_key;
  const session = useQuery({
    queryKey: ["f1-session", key],
    queryFn: () => getF1Session(key ?? 0),
    enabled: key != null,
    staleTime: Infinity,
  });
  const error = sessions.error ?? session.error;

  return (
    <>
      <WorkspaceTabs
        title="F1 analysis"
        tabs={TABS}
        value={tab}
        onChange={setTab}
        right={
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
              {wanted.map((s) => (
                <option key={s.session_key} value={s.session_key}>
                  {s.circuit_short_name}, {s.session_name}
                </option>
              ))}
            </select>
          </>
        }
      />
      <div className="flex-1 px-3 pb-3">
        {error && (
          <p role="alert" className="pb-3 text-sm text-destructive">
            {error.message}
          </p>
        )}
        {!session.data && !error && loading()}
        {session.data && tab === "laps" && (
          <LapBattle key={session.data.session_key} session={session.data} />
        )}
        {session.data && tab === "race" && session.data.is_race && (
          <RaceStory key={session.data.session_key} sessionKey={session.data.session_key} />
        )}
      </div>
    </>
  );
}
