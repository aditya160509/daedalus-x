"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { LockSimple } from "@phosphor-icons/react";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/primitives";
import { Stat } from "@/components/ui/stat";
import { getLeague, listPredictions, scorePrediction } from "@/lib/api/predictions";
import { fmtSec } from "@/lib/format";
import { cn } from "@/lib/utils";

/** Race-day reveal: the newest locked prediction, then the measured time scored against it. */
export function SealedReveal() {
  const cache = useQueryClient();
  const preds = useQuery({ queryKey: ["predictions"], queryFn: listPredictions });
  const league = useQuery({ queryKey: ["prediction-league"], queryFn: getLeague });
  const [measured, setMeasured] = useState("");
  const [confirming, setConfirming] = useState(false);
  const p = preds.data?.at(-1);
  const score = useMutation({
    mutationFn: (seconds: number) => scorePrediction(p!.prediction_id, seconds),
    onSuccess: () => {
      setMeasured("");
      void cache.invalidateQueries({ queryKey: ["prediction-league"] });
      void cache.invalidateQueries({ queryKey: ["evidence"] });
    },
    onSettled: () => setConfirming(false),
  });

  if (preds.isPending) return <Skeleton className="m-4 h-28" />;
  if (preds.isError)
    return (
      <p role="alert" className="p-4 text-sm text-destructive">
        {preds.error.message}
      </p>
    );
  if (!p)
    return (
      <div className="space-y-1.5 p-4 pt-3">
        <p className="text-[0.9375rem]">Nothing is locked yet.</p>
        <p className="text-xs leading-relaxed text-muted-foreground">
          Lock a race time before the run so nobody can say it was changed afterwards.
        </p>
      </div>
    );

  const seconds = Number(measured);
  const ready = measured.trim() !== "" && seconds > 0 && seconds < 120;
  const past = league.data?.predictions.find((row) => row.prediction_id === p.prediction_id);
  return (
    <div className="space-y-5 p-4 pt-3">
      <Stat
        size="lg"
        label={
          <span className="flex items-center gap-1.5" title={p.manifest_hash ?? undefined}>
            <LockSimple className="size-3.5" aria-hidden />
            {p.sealed_at ? `Locked ${new Date(p.sealed_at).toLocaleString("en-GB")}` : "Not locked"}
          </span>
        }
        value={fmtSec(p.predicted.value)}
        unit="s"
        hint={`Expected between ${fmtSec(p.interval_low.value)} and ${fmtSec(p.interval_high.value)} s`}
      />
      {past ? (
        <p role="status" className="text-sm">
          Measured {fmtSec(past.measured_s)} s,{" "}
          <span
            className={cn("font-medium", past.inside_interval ? "text-ok" : "text-destructive")}
          >
            {past.inside_interval ? "inside the range" : "outside the range"}
          </span>
          .
        </p>
      ) : (
        <form
          className="flex flex-wrap items-end gap-2"
          onSubmit={(event) => {
            event.preventDefault();
            if (ready) setConfirming(true);
          }}
        >
          <label htmlFor="measured-time" className="grid gap-1.5 text-xs text-text-2">
            Measured time, seconds
            <Input
              id="measured-time"
              inputMode="decimal"
              value={measured}
              onChange={(event) => setMeasured(event.target.value)}
              className="w-36"
            />
          </label>
          <Button type="submit" disabled={!ready || league.isPending}>
            Reveal
          </Button>
        </form>
      )}
      {score.data && !score.data.recorded && (
        <p className="text-xs text-risk">An earlier result already counts for this prediction.</p>
      )}
      {score.error && (
        <p role="alert" className="text-xs text-destructive">
          {score.error.message}
        </p>
      )}
      <Dialog open={confirming} onOpenChange={setConfirming}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Record {ready ? fmtSec(seconds) : measured} s as the result?</DialogTitle>
            <DialogDescription>
              The first measured result is final. It is saved as evidence, it decides whether the
              prediction was right, and it cannot be edited or deleted. Check for typing mistakes.
            </DialogDescription>
          </DialogHeader>
          <div className="flex justify-end gap-2">
            <Button variant="ghost" onClick={() => setConfirming(false)}>
              Go back
            </Button>
            <Button disabled={score.isPending} onClick={() => score.mutate(seconds)}>
              {score.isPending ? "Saving…" : "Save as final"}
            </Button>
          </div>
        </DialogContent>
      </Dialog>
    </div>
  );
}
