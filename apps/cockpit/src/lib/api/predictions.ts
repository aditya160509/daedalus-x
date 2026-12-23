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

const ScoreResult = z.looseObject({ inside_interval: z.boolean() });

export const scorePrediction = (id: string, measured_s: number) =>
  request(`/v1/predictions/${id}/score`, ScoreResult, {
    method: "POST",
    body: JSON.stringify({ measured_value: measured_s, unit: "s" }),
  });
