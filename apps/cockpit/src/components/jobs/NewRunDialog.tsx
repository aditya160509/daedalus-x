"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, Plus } from "@phosphor-icons/react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import { Field } from "@/components/ui/field";
import { Fold } from "@/components/ui/fold";
import { Input } from "@/components/ui/input";
import { Slider } from "@/components/ui/slider";
import { listCfdRuns } from "@/lib/api/cfd";
import { listDesigns } from "@/lib/api/design";
import { listJobs, startJob, submitCfdJob } from "@/lib/api/jobs";
import { designName } from "@/lib/names";
import { useSettings } from "@/lib/settings";
import { cn } from "@/lib/utils";
import { suggestRunId, usualSeconds } from "./jobMath";

const FIDELITY = [
  { value: "quick", title: "Quick", text: "Coarse cells. Compare ideas and see the flow." },
  { value: "final", title: "Final", text: "Fine cells. For numbers you will quote." },
] as const;

/** Pick a car, set the air speed, go. The solver starts here; nothing else has to be launched. */
export function NewRunDialog({ initialDesign }: { initialDesign?: string } = {}) {
  const [open, setOpen] = useState(false);
  const designs = useQuery({ queryKey: ["designs"], queryFn: listDesigns });
  const runs = useQuery({ queryKey: ["cfd-runs"], queryFn: listCfdRuns });
  const jobs = useQuery({ queryKey: ["jobs"], queryFn: listJobs, enabled: open });
  const { maxRanks } = useSettings();
  const [selected, setSelected] = useState(initialDesign ?? "");
  const design = selected || designs.data?.[0]?.design_id || "";
  const [speed, setSpeed] = useState(20);
  const [fidelity, setFidelity] = useState<"quick" | "final">("quick");
  const [cores, setCores] = useState<number | null>(null);
  const [customId, setCustomId] = useState("");
  const taken = [
    ...(runs.data?.map((r) => r.run_id) ?? []),
    ...(jobs.data?.flatMap((j) => (typeof j.params.run === "string" ? [j.params.run] : [])) ?? []),
  ];
  const run = customId || suggestRunId(design, speed, fidelity, taken);
  const busy = jobs.data?.some((j) => j.state === "running" && j.kind === "cfd_run") ?? false;
  const usual = usualSeconds(jobs.data ?? [], fidelity);
  const cache = useQueryClient();
  const submit = useMutation({
    mutationFn: async () => {
      const job = await submitCfdJob({
        design,
        run,
        speed,
        fidelity,
        procs: Math.min(cores ?? maxRanks, maxRanks),
      });
      return busy ? job : startJob(job.id);
    },
    onSuccess: () => {
      setOpen(false);
      setCustomId("");
      if (busy)
        toast("Added to the queue", { description: "Start it from Runs when this one ends." });
      else toast.success("The solver is running", { description: "Follow it under Runs." });
    },
    onSettled: () => void cache.invalidateQueries({ queryKey: ["jobs"] }),
  });

  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild>
        <Button size="sm">
          <Plus />
          New run
        </Button>
      </DialogTrigger>
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>New wind tunnel run</DialogTitle>
          <DialogDescription>
            Solves the air around the car on this Mac.
            {usual != null &&
              ` The last ones like this took about ${Math.max(1, Math.round(usual / 60))} min.`}
          </DialogDescription>
        </DialogHeader>
        <form
          className="grid gap-5"
          onSubmit={(e) => {
            e.preventDefault();
            submit.mutate();
          }}
        >
          <fieldset className="grid gap-2">
            <legend className="mb-2 text-sm">Car</legend>
            <div className="grid max-h-44 gap-1 overflow-y-auto">
              {designs.data?.map((d) => (
                <label
                  key={d.design_id}
                  className="flex cursor-pointer items-center gap-3 rounded-lg bg-secondary px-3 py-2 text-sm text-text-2 transition-colors hover:text-foreground has-checked:bg-accent has-checked:text-foreground has-focus-visible:ring-2 has-focus-visible:ring-ring"
                >
                  <input
                    type="radio"
                    name="design"
                    className="sr-only"
                    checked={design === d.design_id}
                    onChange={() => {
                      setSelected(d.design_id);
                      setCustomId("");
                    }}
                  />
                  <span className="min-w-0 flex-1 truncate">{designName(d.design_id)}</span>
                  <span className="tabular text-xs text-text-3">
                    {(d.frontal_area_m2 * 1e4).toFixed(1)} cm² front
                  </span>
                  <Check
                    aria-hidden
                    className={cn("size-4", design === d.design_id ? "opacity-100" : "opacity-0")}
                  />
                </label>
              ))}
              {designs.data?.length === 0 && (
                <p className="text-sm text-muted-foreground">
                  Import a car in Design Studio first.
                </p>
              )}
              {designs.isError && (
                <p role="alert" className="text-sm text-danger">
                  The cars could not be loaded: {designs.error.message}
                </p>
              )}
            </div>
          </fieldset>

          <div className="grid gap-3">
            <div className="flex items-baseline justify-between">
              <span className="text-sm">Air speed</span>
              <span>
                <span className="figure text-3xl font-semibold">{speed}</span>{" "}
                <span className="text-sm text-text-2">m/s</span>
              </span>
            </div>
            <Slider
              aria-label="Air speed in metres per second"
              min={5}
              max={40}
              step={1}
              value={[speed]}
              onValueChange={(next: number[]) => next[0] !== undefined && setSpeed(next[0])}
            />
          </div>

          <fieldset>
            <legend className="mb-2 text-sm">Detail</legend>
            <div className="grid grid-cols-2 gap-2">
              {FIDELITY.map((f) => (
                <label
                  key={f.value}
                  className="cursor-pointer rounded-lg bg-secondary p-3 text-sm transition-colors has-checked:bg-accent has-focus-visible:ring-2 has-focus-visible:ring-ring"
                >
                  <input
                    type="radio"
                    name="fidelity"
                    className="sr-only"
                    checked={fidelity === f.value}
                    onChange={() => setFidelity(f.value)}
                  />
                  <span className="flex items-center justify-between font-medium">
                    {f.title}
                    <Check
                      aria-hidden
                      className={cn("size-4", fidelity === f.value ? "opacity-100" : "opacity-0")}
                    />
                  </span>
                  <span className="mt-1 block text-xs text-text-2">{f.text}</span>
                </label>
              ))}
            </div>
          </fieldset>

          <Fold title="More">
            <div className="grid grid-cols-[1fr_7rem] gap-3">
              <Field label="Name">
                <Input
                  required
                  pattern="[a-z0-9_]{3,64}"
                  title="3 to 64 small letters, digits or underscores"
                  value={run}
                  onChange={(e) => setCustomId(e.target.value)}
                />
              </Field>
              <Field label="Processor cores">
                <Input
                  type="number"
                  min={1}
                  max={maxRanks}
                  required
                  value={cores ?? maxRanks}
                  onChange={(e) => setCores(e.target.valueAsNumber || 1)}
                />
              </Field>
            </div>
          </Fold>

          {submit.error && (
            <p role="alert" className="text-sm text-danger">
              {submit.error.message}
            </p>
          )}
          <div className="flex items-center justify-between gap-4">
            <p className="text-xs text-text-3">
              {busy
                ? "Another run is using the computer."
                : "The Mac will be busy while it solves."}
            </p>
            <Button disabled={!design || submit.isPending} type="submit">
              {submit.isPending ? "Starting…" : busy ? "Add to queue" : "Start the wind"}
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
}
