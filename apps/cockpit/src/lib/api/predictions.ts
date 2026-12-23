import { z } from "zod";
import { request } from "./client";

// Sealed predictions (T09)
const Qty = z.object({ value: z.number(), unit: z.string() });

const SealedPrediction = z.looseObject({
  prediction_id: z.string(),
  predicted: Qty,
  interval_low: Qty,
  interval_high: Qty,
  sealed_at: z.string().nullable(),
  manifest_hash: z.string().nullable(),
});

type SealedPrediction = z.infer<typeof SealedPrediction>;

export const listPredictions = () => request("/v1/predictions", z.array(SealedPrediction));

const ScoreResult = z.looseObject({
  inside_interval: z.boolean(),
  error: z.number(),
  /** False when an earlier result already counts for this prediction. */
  recorded: z.boolean(),
});

export const scorePrediction = (id: string, measured_s: number) =>
  request(`/v1/predictions/${id}/score`, ScoreResult, {
    method: "POST",
    body: JSON.stringify({ measured_value: measured_s, unit: "s" }),
  });

const League = z.object({
  scored: z.number(),
  awaiting_result: z.number(),
  excluded_broken_seal: z.number(),
  inside_share: z.number().nullable(),
  nominal_level: z.number().nullable(),
  mean_absolute_error_ms: z.number().nullable(),
  bias_ms: z.number().nullable(),
  predictions: z.array(
    z.object({
      prediction_id: z.string(),
      design_id: z.string(),
      measured_at: z.string(),
      predicted_s: z.number(),
      interval_low_s: z.number(),
      interval_high_s: z.number(),
      measured_s: z.number(),
      error_ms: z.number(),
      inside_interval: z.boolean(),
    }),
  ),
  status: z.enum(["scored", "no_scored_predictions"]),
  assumptions: z.array(z.string()),
});

export type League = z.infer<typeof League>;

export const getLeague = () => request("/v1/evidence/league", League);
