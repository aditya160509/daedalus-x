"use client";

import Link from "next/link";
import { PageBar } from "@/components/shell/WorkspaceTabs";
import { useState, type ReactNode } from "react";
import { Input } from "@/components/ui/input";
import { useSettings, updateSettings } from "@/lib/settings";

function Group({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="space-y-2">
      <h2 className="label-caps px-1">{title}</h2>
      <div className="divide-y rounded-lg border border-border/80 bg-card shadow-panel">
        {children}
      </div>
    </section>
  );
}

function Row({
  label,
  description,
  control,
}: {
  label: string;
  description: string;
  control: ReactNode;
}) {
  return (
    <div className="grid grid-cols-[1fr_auto] items-center gap-6 px-4 py-3 transition-colors duration-150 hover:bg-white/[0.015]">
      <div className="min-w-0">
        <p className="text-sm font-medium">{label}</p>
        <p className="mt-0.5 text-xs text-muted-foreground">{description}</p>
      </div>
      <div className="text-right text-sm">{control}</div>
    </div>
  );
}

export function SettingsPanel() {
  const { maxRanks } = useSettings();
  // Draft text lets the user clear the field while typing; only a valid value is saved.
  const [draft, setDraft] = useState<string | null>(null);
  const shown = draft ?? String(maxRanks);
  const parsed = Number(shown);
  const valid = Number.isInteger(parsed) && parsed >= 1 && parsed <= 8;

  return (
    <>
      <PageBar title="Settings" />
      <div className="mx-auto w-full max-w-2xl space-y-7 px-6 py-7 sm:px-8">
        <Group title="Solver">
          <Row
            label="Max MPI ranks per job"
            description="Upper limit for the Requested MPI ranks field in New run. Between 1 and 8."
            control={
              <div className="flex flex-col items-end gap-1">
                <Input
                  aria-label="Max MPI ranks per job"
                  aria-invalid={!valid}
                  type="number"
                  inputMode="numeric"
                  min={1}
                  max={8}
                  step={1}
                  value={shown}
                  onChange={(e) => {
                    setDraft(e.target.value);
                    const next = Number(e.target.value);
                    if (Number.isInteger(next) && next >= 1 && next <= 8) {
                      updateSettings({ maxRanks: next });
                      setDraft(null);
                    }
                  }}
                  onBlur={() => setDraft(null)}
                  className="tabular h-8 w-20 text-right text-sm"
                />
                {!valid && <span className="text-xs text-destructive">Enter 1 to 8</span>}
              </div>
            }
          />
        </Group>

        <Group title="Demo">
          <Row
            label="Frozen engineering snapshot"
            description="Open saved result summaries in a lightweight read-only view."
            control={
              <Link href="/demo" className="underline underline-offset-4">
                Open demo
              </Link>
            }
          />
        </Group>
      </div>
    </>
  );
}
