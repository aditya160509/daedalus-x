"use client";

import type { Ref } from "react";
import type { DesignView } from "@/scene/design/createDesign";

const HALF = 26;
const FACES: { view: DesignView; name: string; turn: string }[] = [
  { view: "side", name: "Left", turn: "" },
  { view: "right", name: "Right", turn: "rotateY(180deg)" },
  { view: "front", name: "Front", turn: "rotateY(-90deg)" },
  { view: "rear", name: "Rear", turn: "rotateY(90deg)" },
  { view: "top", name: "Top", turn: "rotateX(90deg)" },
  { view: "bottom", name: "Under", turn: "rotateX(-90deg)" },
];

/** A cube that turns with the car; a click on a face looks at the car from that side. */
export function ViewCube({
  ref,
  onView,
  shown,
}: {
  ref: Ref<HTMLDivElement>;
  onView: (view: DesignView) => void;
  shown: boolean;
}) {
  return (
    <div
      hidden={!shown}
      className="absolute bottom-24 left-10 size-[52px]"
      style={{ perspective: 320 }}
    >
      <div ref={ref} className="size-full" style={{ transformStyle: "preserve-3d" }}>
        {FACES.map((face) => (
          <button
            key={face.view}
            type="button"
            aria-label={`View from ${face.name.toLowerCase()}`}
            onClick={() => onView(face.view)}
            className="absolute inset-0 border border-line-strong bg-popover/95 text-[11px] text-text-2 backface-hidden hover:bg-brand hover:text-white"
            style={{ transform: `${face.turn} translateZ(${HALF}px)` }}
          >
            {face.name}
          </button>
        ))}
      </div>
    </div>
  );
}
