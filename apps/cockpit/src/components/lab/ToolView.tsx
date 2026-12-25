"use client";

import { keepPreviousData, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { toast } from "sonner";
import { Field, selectClass } from "@/components/ui/field";
import { Button, EmptyState, Panel, Skeleton } from "@/components/ui/primitives";
import { Input } from "@/components/ui/input";
import { listDesigns } from "@/lib/api/design";
import { runTool, savedInputs, type LabField, type LabInputs, type LabTool } from "@/lib/api/lab";
import { HOSTED } from "@/lib/hosted";
import { useDebouncedValue } from "@/lib/useDebouncedValue";
import { ReportView } from "./ReportView";
import { VideoTracker } from "./VideoTracker";

const header = (field: LabField) => field.columns.map((c) => c.replace(/[$?]+$/, "")).join(",");

function CsvInput({
  field,
  value,
  onChange,
}: {
  field: LabField;
  value: string;
  onChange: (v: string) => void;
}) {
  return (
    <div className="grid gap-1.5">
      <Field label={field.label} hint={field.help || `Columns: ${header(field)}`}>
        <textarea
          value={value}
          onChange={(e) => onChange(e.target.value)}
          rows={6}
          spellCheck={false}
          placeholder={header(field)}
          className="w-full rounded-md border border-input bg-transparent p-2 font-mono text-xs text-foreground outline-none focus-visible:ring-2 focus-visible:ring-ring"
        />
      </Field>
      <Field label="Or load a CSV file">
        <input
          type="file"
          accept=".csv,.txt,text/csv"
          className="text-xs text-muted-foreground"
          onChange={(e) => {
            const file = e.target.files?.[0];
            if (!file) return;
            void file.text().then(onChange);
          }}
        />
      </Field>
    </div>
  );
}

function ToolForm({ tool, initial }: { tool: LabTool; initial: LabInputs }) {
  const [inputs, setInputs] = useState<LabInputs>(initial);
  const live = useDebouncedValue(inputs, 300);
  const queryClient = useQueryClient();
  const report = useQuery({
    queryKey: ["lab-run", tool.id, live],
    queryFn: () => runTool(tool.id, live, false),
    placeholderData: keepPreviousData,
    retry: false,
  });
  const designs = useQuery({
    queryKey: ["designs"],
    queryFn: listDesigns,
    enabled: tool.fields.some((f) => f.kind === "design"),
    staleTime: 60_000,
  });
  const set = (name: string, value: string) => setInputs((old) => ({ ...old, [name]: value }));
  const save = async () => {
    try {
      await runTool(tool.id, inputs, true);
      queryClient.removeQueries({ queryKey: ["lab-saved", tool.id] });
      // Some tools record something on save, so their report changes.
      await queryClient.invalidateQueries({ queryKey: ["lab-run", tool.id] });
      toast.success("Saved");
    } catch (error) {
      toast.error(error instanceof Error ? error.message : "Could not save");
    }
  };

  const control = (f: LabField) => {
    const value = String(inputs[f.name] ?? f.default);
    if (f.kind === "csv")
      return <CsvInput key={f.name} field={f} value={value} onChange={(v) => set(f.name, v)} />;
    if (f.kind === "slider")
      return (
        <Field key={f.name} label={`${f.label}: ${Number(value).toFixed(2)} ${f.unit}`}>
          <input
            type="range"
            min={f.min ?? 0}
            max={f.max ?? 1}
            step={((f.max ?? 1) - (f.min ?? 0)) / 100}
            value={value}
            onChange={(e) => set(f.name, e.target.value)}
            className="w-full accent-brand"
          />
        </Field>
      );
    const options =
      f.kind === "design" ? ["", ...(designs.data?.map((d) => d.design_id) ?? [])] : f.options;
    return (
      <Field key={f.name} label={f.unit ? `${f.label} (${f.unit})` : f.label} hint={f.help}>
        {f.kind === "select" || f.kind === "design" ? (
          <select
            value={value}
            onChange={(e) => set(f.name, e.target.value)}
            className={selectClass}
          >
            {options.map((o) => (
              <option key={o} value={o}>
                {o || "Default car"}
              </option>
            ))}
          </select>
        ) : (
          <Input
            type={f.kind === "number" ? "number" : "text"}
            step="any"
            min={f.min ?? undefined}
            max={f.max ?? undefined}
            value={value}
            onChange={(e) => set(f.name, e.target.value)}
            className="h-8 text-sm"
          />
        )}
      </Field>
    );
  };

  return (
    <div className="grid items-start gap-3 lg:grid-cols-[18rem_minmax(0,1fr)]">
      {tool.fields.length > 0 ? (
        <Panel
          title="Inputs"
          description={tool.about}
          actions={!HOSTED && <Button onClick={() => void save()}>Save</Button>}
          bodyClassName="grid gap-3 p-4 pt-1"
        >
          {tool.fields.map(control)}
        </Panel>
      ) : (
        <p className="text-sm text-muted-foreground">{tool.about}</p>
      )}
      <div className="grid content-start gap-3" aria-live="polite">
        {tool.id === "camera" && (
          <VideoTracker
            mode="points"
            fps={Number(inputs.playback_fps ?? 240)}
            onCsv={(csv) => set("track", csv)}
          />
        )}
        {tool.id === "spindown" && (
          <VideoTracker mode="turns" fps={240} onCsv={(csv) => set("turns", csv)} />
        )}
        {report.error ? (
          <p role="alert" className="text-sm text-destructive">
            {report.error.message}
          </p>
        ) : !report.data ? (
          <Skeleton className="h-64" />
        ) : report.data.empty ? (
          <Panel title={tool.title}>
            <EmptyState icon={null} title="No measurements yet">
              {report.data.empty}
            </EmptyState>
          </Panel>
        ) : (
          <ReportView report={report.data} />
        )}
      </div>
    </div>
  );
}

/** Starts from the inputs the team last saved. */
export function ToolView({ tool }: { tool: LabTool }) {
  const saved = useQuery({
    queryKey: ["lab-saved", tool.id],
    queryFn: () => savedInputs(tool.id),
    staleTime: Number.POSITIVE_INFINITY,
  });
  if (saved.isPending) return <Skeleton className="h-64" />;
  return <ToolForm key={tool.id} tool={tool} initial={saved.data ?? {}} />;
}
