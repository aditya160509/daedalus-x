"use client";

import { useMutation, useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Button, Panel, ProvenanceBadge, Skeleton } from "@/components/ui/primitives";
import { Input } from "@/components/ui/input";
import { designName } from "@/lib/names";
import { physicalReadingSubjects, savePhysicalReading } from "@/lib/api/data";

const READINGS = [
  ["part_mass", "Part mass", "g"],
  ["caliper_dimension", "Size, by caliper", "mm"],
  ["coast_down_speed", "Push test, start speed", "m/s"],
  ["coast_down_distance", "Push test, distance", "m"],
  ["tether_force", "Tether drag", "N"],
  ["load_test_force", "Load test, force", "N"],
  ["load_test_deflection", "Load test, bend", "mm"],
] as const;

export function PhysicalReadings() {
  const subjects = useQuery({
    queryKey: ["physical-reading-subjects"],
    queryFn: physicalReadingSubjects,
  });
  const save = useMutation({ mutationFn: savePhysicalReading });
  const [subject, setSubject] = useState("");
  const [kind, setKind] = useState<string>(READINGS[0][0]);
  const [reading, setReading] = useState("");
  const [source, setSource] = useState("");
  const unit = READINGS.find(([id]) => id === kind)?.[2];

  return (
    <Panel
      title="Record a measurement"
      actions={<ProvenanceBadge value="measured" />}
      description="Stored exactly as you type it. Give readings from one test the same test name."
      bodyClassName="space-y-4 p-4 pt-3"
    >
      {subjects.error && (
        <p role="alert" className="text-xs text-destructive">
          {subjects.error.message}
        </p>
      )}
      {subjects.isPending && <Skeleton className="h-32" />}
      {subjects.data?.length === 0 && (
        <p className="text-xs text-muted-foreground">
          Import a design first, so the reading has something to belong to.
        </p>
      )}
      <form
        className="grid max-w-2xl gap-4 sm:grid-cols-2"
        onSubmit={(event) => {
          event.preventDefault();
          save.mutate({ subject_id: subject, kind, reading: Number(reading), source });
        }}
      >
        <label className="grid content-start gap-1.5 text-xs text-text-2">
          Design or build
          <select
            className="h-8 min-w-0 px-2.5 text-sm"
            value={subject}
            onChange={(event) => setSubject(event.target.value)}
            required
          >
            <option value="">Choose…</option>
            {subjects.data?.map((id) => (
              <option key={id} value={id}>
                {designName(id)}
              </option>
            ))}
          </select>
        </label>
        <label className="grid content-start gap-1.5 text-xs text-text-2">
          What you measured
          <select
            className="h-8 min-w-0 px-2.5 text-sm"
            value={kind}
            onChange={(event) => {
              setKind(event.target.value);
              setReading("");
            }}
          >
            {READINGS.map(([id, name]) => (
              <option key={id} value={id}>
                {name}
              </option>
            ))}
          </select>
        </label>
        <label htmlFor="physical-value" className="grid content-start gap-1.5 text-xs text-text-2">
          Reading, {unit}
          <Input
            id="physical-value"
            type="number"
            min={0}
            step="any"
            value={reading}
            required
            onChange={(event) => setReading(event.target.value)}
          />
        </label>
        <label htmlFor="physical-source" className="grid content-start gap-1.5 text-xs text-text-2">
          Part or test name, and instrument
          <Input
            id="physical-source"
            value={source}
            required
            maxLength={300}
            onChange={(event) => setSource(event.target.value)}
          />
        </label>
        <Button
          className="justify-self-start"
          type="submit"
          disabled={!subject || !source.trim() || save.isPending}
        >
          {save.isPending ? "Saving…" : "Save reading"}
        </Button>
        {save.error && (
          <p role="alert" className="text-xs text-destructive">
            {save.error.message}
          </p>
        )}
        {save.data && (
          <p role="status" className="self-center text-xs text-ok">
            Saved as evidence.
          </p>
        )}
      </form>
    </Panel>
  );
}
