"use client";

import {
  Check,
  PencilSimple as Pencil,
  FloppyDisk as Save,
  Trash as Trash2,
} from "@phosphor-icons/react";
import { useEffect, useRef, useState } from "react";
import { Input } from "@/components/ui/input";
import { Button, Panel } from "@/components/ui/primitives";
import { newPresetId, sanitizePreset, type RacePreset } from "./presets";

/** Save / rename / delete what-if presets in localStorage . */
export function PresetPanel({
  presets,
  note,
  current,
  onAdd,
  onRename,
  onDelete,
  onApply,
}: {
  presets: RacePreset[];
  note: string | null;
  current: Pick<
    RacePreset,
    "massG" | "cdaCm2" | "crr" | "thrustScale" | "trackM" | "rho" | "model"
  >;
  onAdd: (preset: RacePreset) => void;
  onRename: (id: string, name: string) => void;
  onDelete: (id: string) => void;
  onApply: (preset: RacePreset) => void;
}) {
  const [name, setName] = useState("");
  const [editingId, setEditingId] = useState<string | null>(null);
  const [draft, setDraft] = useState("");
  const renameInput = useRef<HTMLInputElement>(null);
  useEffect(() => {
    if (editingId) renameInput.current?.focus();
  }, [editingId]);

  const save = () => {
    const preset = sanitizePreset({ ...current, id: newPresetId(), name });
    if (!preset) return;
    onAdd(preset);
    setName("");
  };

  const commitRename = (id: string) => {
    if (draft.trim()) onRename(id, draft.trim());
    setEditingId(null);
  };

  return (
    <Panel
      title="Saved setups"
      description="Kept in this browser only. A saved setup can race against the current one."
      bodyClassName="space-y-3 p-4 pt-2"
      className="shrink-0"
    >
      <div className="flex gap-1.5">
        <Input
          value={name}
          onChange={(event) => setName(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === "Enter") save();
          }}
          placeholder="Name, like heavy nose"
          aria-label="Name for this setup"
          maxLength={60}
        />
        <Button onClick={save} disabled={!name.trim()}>
          <Save size={13} /> Save
        </Button>
      </div>
      {note && (
        <p role="alert" className="text-xs text-risk">
          {note}
        </p>
      )}
      {presets.length === 0 ? (
        <p className="text-xs leading-relaxed text-muted-foreground">
          None yet. Name the current inputs to keep them.
        </p>
      ) : (
        <ul className="space-y-1" aria-label="Saved setups">
          {presets.map((preset) => (
            <li key={preset.id} className="group flex items-center gap-1.5 text-xs">
              {editingId === preset.id ? (
                <>
                  <input
                    ref={renameInput}
                    value={draft}
                    onChange={(event) => setDraft(event.target.value)}
                    onKeyDown={(event) => {
                      if (event.key === "Enter") commitRename(preset.id);
                      if (event.key === "Escape") setEditingId(null);
                    }}
                    onBlur={() => commitRename(preset.id)}
                    aria-label="New name"
                    maxLength={60}
                    className="h-7 min-w-0 flex-1 rounded-md bg-input px-2 outline-none focus-visible:ring-2 focus-visible:ring-ring"
                  />
                  <button
                    type="button"
                    aria-label={`Keep new name for ${preset.name}`}
                    onClick={() => commitRename(preset.id)}
                    className="text-muted-foreground hover:text-foreground"
                  >
                    <Check size={13} />
                  </button>
                </>
              ) : (
                <>
                  <button
                    type="button"
                    onClick={() => onApply(preset)}
                    className="min-w-0 flex-1 truncate text-left text-text-2 hover:underline"
                    title={`Apply ${preset.name}: ${preset.massG} g, ${preset.cdaCm2} cm²`}
                  >
                    {preset.name}
                  </button>
                  <span className="shrink-0 text-xs text-muted-foreground">
                    {preset.cdaCm2} cm², {preset.massG} g
                  </span>
                  <button
                    type="button"
                    aria-label={`Rename ${preset.name}`}
                    onClick={() => {
                      setEditingId(preset.id);
                      setDraft(preset.name);
                    }}
                    className="text-muted-foreground rounded opacity-0 outline-none transition-opacity group-hover:opacity-100 focus-visible:opacity-100 focus-visible:ring-2 focus-visible:ring-ring hover:text-foreground"
                  >
                    <Pencil size={12} />
                  </button>
                  <button
                    type="button"
                    aria-label={`Delete ${preset.name}`}
                    onClick={() => onDelete(preset.id)}
                    className="text-muted-foreground rounded opacity-0 outline-none transition-opacity group-hover:opacity-100 focus-visible:opacity-100 focus-visible:ring-2 focus-visible:ring-ring hover:text-danger"
                  >
                    <Trash2 size={12} />
                  </button>
                </>
              )}
            </li>
          ))}
        </ul>
      )}
    </Panel>
  );
}
