"use client";

import { useEffect, useState, useRef } from "react";
import { Field } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Button, Panel } from "@/components/ui/primitives";
import { trackCsv, type Frame, type Point } from "./trackPoints";

interface Props {
  /** "points" marks nose and tail per frame; "turns" logs the time of each full wheel turn. */
  mode: "points" | "turns";
  fps: number;
  onCsv: (csv: string) => void;
}

/** Marks a slow-motion video in the browser. The video never leaves this computer. */
export function VideoTracker({ mode, fps, onCsv }: Props) {
  const video = useRef<HTMLVideoElement>(null);
  const [url, setUrl] = useState("");
  const [knownMm, setKnownMm] = useState("200");
  const [scalePoints, setScalePoints] = useState<Point[]>([]);
  const [nose, setNose] = useState<Point | null>(null);
  const [frames, setFrames] = useState<Frame[]>([]);
  const [turns, setTurns] = useState<number[]>([]);
  useEffect(() => () => URL.revokeObjectURL(url), [url]);

  const [a, b] = scalePoints;
  const span = a && b ? Math.hypot(a[0] - b[0], a[1] - b[1]) : 0;
  const scaled = span > 0 && Number(knownMm) > 0;
  const step = (n: number) => {
    const v = video.current;
    if (v) v.currentTime = Math.max(0, v.currentTime + n / (fps > 0 ? fps : 30));
  };

  const click = (event: React.MouseEvent<HTMLVideoElement>) => {
    const v = video.current;
    if (!v || mode !== "points") return;
    const box = v.getBoundingClientRect();
    const at: Point = [
      ((event.clientX - box.left) / box.width) * v.videoWidth,
      ((event.clientY - box.top) / box.height) * v.videoHeight,
    ];
    if (scalePoints.length < 2) setScalePoints([...scalePoints, at]);
    else if (!nose) setNose(at);
    else {
      const next = [
        ...frames.filter((f) => f.t !== v.currentTime),
        { t: v.currentTime, nose, tail: at },
      ];
      setFrames(next);
      setNose(null);
      if (scaled) onCsv(trackCsv(next, Number(knownMm) / span, v.videoHeight));
      step(1);
    }
  };

  const markTurn = () => {
    const v = video.current;
    if (!v) return;
    const next = [...turns, v.currentTime].toSorted((x, y) => x - y);
    setTurns(next);
    onCsv(["wheel,time_s", ...next.map((t) => `1,${t.toFixed(5)}`)].join("\n"));
  };

  const prompt =
    mode === "turns"
      ? `Step to the frame where the mark passes, then press Mark turn. ${turns.length} marked.`
      : scalePoints.length < 2
        ? "Click two points a known distance apart."
        : `Click the ${nose ? "tail" : "nose"} of the car. ${frames.length} frames marked.`;

  return (
    <Panel title="Video tracker" bodyClassName="grid gap-3 p-4 pt-1">
      <input
        type="file"
        accept="video/*"
        aria-label="Choose a slow-motion video"
        className="text-xs text-muted-foreground"
        onChange={(e) => {
          const file = e.target.files?.[0];
          if (!file) return;
          setUrl(URL.createObjectURL(file));
          setScalePoints([]);
          setFrames([]);
          setTurns([]);
          setNose(null);
        }}
      />
      {url && (
        <>
          {/* A silent test clip: there is nothing to caption. */}
          {/* oxlint-disable-next-line jsx-a11y/media-has-caption, jsx-a11y/click-events-have-key-events, jsx-a11y/no-noninteractive-element-interactions */}
          <video ref={video} src={url} muted playsInline onClick={click} className="w-full" />
          <p className="text-xs text-muted-foreground" aria-live="polite">
            {prompt}
          </p>
          <div className="flex flex-wrap items-end gap-2">
            <Button onClick={() => step(-10)}>-10</Button>
            <Button onClick={() => step(-1)}>-1 frame</Button>
            <Button onClick={() => step(1)}>+1 frame</Button>
            <Button onClick={() => step(10)}>+10</Button>
            {mode === "turns" ? (
              <Button variant="primary" onClick={markTurn}>
                Mark turn
              </Button>
            ) : (
              <Field label="Known distance (mm)" className="w-40">
                <Input
                  type="number"
                  value={knownMm}
                  onChange={(e) => setKnownMm(e.target.value)}
                  className="h-8 text-sm"
                />
              </Field>
            )}
          </div>
        </>
      )}
    </Panel>
  );
}
