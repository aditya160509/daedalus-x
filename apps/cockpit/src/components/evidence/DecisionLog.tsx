"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { listEvidenceDecisions, saveEvidenceDecision } from "@/lib/api/evidence";

const ids = (text: string) => [
  ...new Set(
    text
      .trim()
      .split(/[\s,]+/)
      .filter(Boolean),
  ),
];

export function DecisionLog() {
  const [candidateText, setCandidates] = useState("");
  const [supportText, setSupport] = useState("");
  const [selected, setSelected] = useState("");
  const [reviewer, setReviewer] = useState("");
  const [rationale, setRationale] = useState("");
  const cache = useQueryClient();
  const history = useQuery({ queryKey: ["evidence-decisions"], queryFn: listEvidenceDecisions });
  const save = useMutation({
    mutationFn: saveEvidenceDecision,
    onSuccess: () => {
      setRationale("");
      void cache.invalidateQueries({ queryKey: ["evidence-decisions"] });
      void cache.invalidateQueries({ queryKey: ["evidence"] });
      void cache.invalidateQueries({ queryKey: ["evidence-lineage"] });
    },
  });
  const candidateIds = ids(candidateText);
  const supportingIds = ids(supportText);
  const valid =
    candidateIds.length >= 2 &&
    candidateIds.includes(selected) &&
    supportingIds.length >= 1 &&
    rationale.trim().length >= 5 &&
    reviewer.trim().length > 0;
  const error = save.error ?? history.error;
  return (
    <section
      className="min-h-0 flex-1 space-y-4 overflow-y-auto p-4"
      aria-label="Engineering decision log"
    >
      <form
        className="grid gap-2"
        onSubmit={(event) => {
          event.preventDefault();
          if (valid)
            save.mutate({
              candidate_ids: candidateIds,
              accepted_id: selected,
              supporting_ids: supportingIds,
              rationale,
              reviewer,
            });
        }}
      >
        <p className="text-xs text-muted-foreground">
          Use record IDs from Evidence Timeline. Every candidate and source must exist before a
          decision can be saved.
        </p>
        <label htmlFor="decision-candidates" className="grid gap-1 text-xs">
          Candidate record IDs
          <Input
            id="decision-candidates"
            value={candidateText}
            maxLength={2000}
            onChange={(e) => setCandidates(e.target.value)}
          />
        </label>
        <label className="grid gap-1 text-xs">
          Accepted record
          <select
            value={candidateIds.includes(selected) ? selected : ""}
            onChange={(e) => setSelected(e.target.value)}
            className="h-8 rounded border bg-background px-2"
          >
            <option value="">Select…</option>
            {candidateIds.map((id) => (
              <option key={id}>{id}</option>
            ))}
          </select>
        </label>
        <label htmlFor="decision-support" className="grid gap-1 text-xs">
          Supporting source IDs
          <Input
            id="decision-support"
            value={supportText}
            maxLength={3000}
            onChange={(e) => setSupport(e.target.value)}
          />
        </label>
        <label htmlFor="decision-reviewer" className="grid gap-1 text-xs">
          Engineer / reviewer
          <Input
            id="decision-reviewer"
            value={reviewer}
            maxLength={120}
            onChange={(e) => setReviewer(e.target.value)}
          />
        </label>
        <label htmlFor="decision-rationale" className="grid gap-1 text-xs">
          Engineering rationale
          <textarea
            id="decision-rationale"
            value={rationale}
            maxLength={2000}
            className="min-h-20 rounded border bg-background p-2"
            onChange={(e) => setRationale(e.target.value)}
          />
        </label>
        <Button type="submit" size="sm" disabled={!valid || save.isPending}>
          Record decision
        </Button>
      </form>
      {error && (
        <p role="alert" className="text-xs text-destructive">
          {error.message}
        </p>
      )}
      {save.data && (
        <p role="status" className="text-xs">
          Saved {save.data.decision_id}.
        </p>
      )}
      {history.data?.length === 0 && (
        <p className="text-xs text-muted-foreground">No engineering decisions recorded yet.</p>
      )}
      {history.data?.map((entry) => (
        <article key={entry.decision_id} className="space-y-1 rounded border p-3 text-xs">
          <h3 className="font-medium">{entry.accepted_id}</h3>
          <p className="whitespace-pre-wrap">{entry.rationale}</p>
          <p className="break-all text-muted-foreground">
            Candidates {entry.candidate_ids.join(", ")}
          </p>
          <p className="break-all text-muted-foreground">
            Sources {entry.supporting_ids.join(", ")}
          </p>
          <p className="text-muted-foreground">
            {entry.reviewer} · {new Date(entry.created_at).toLocaleString()}
          </p>
        </article>
      ))}
    </section>
  );
}
