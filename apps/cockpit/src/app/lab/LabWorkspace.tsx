"use client";

import { useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { ToolView } from "@/components/lab/ToolView";
import { DesignFactoryPanel } from "@/components/pitwall/DesignFactoryPanel";
import { PointsMapPanel } from "@/components/pointsmap/PointsMapPanel";
import { BlackBoxPanel } from "@/components/race/BlackBoxPanel";
import { PageBar, WorkspaceTabs } from "@/components/shell/WorkspaceTabs";
import { SegmentedControl, Skeleton } from "@/components/ui/primitives";
import { listDesigns } from "@/lib/api/design";
import { listTools } from "@/lib/api/lab";

/** Tools with a page of their own; the rest are drawn from what the server lists. */
const BLACK_BOX = "black-box";
const POINTS_MAP = "points-map";
const FACTORY = "design-factory";
const OWN = [
  { id: BLACK_BOX, label: "Black box" },
  { id: POINTS_MAP, label: "Points map" },
  { id: FACTORY, label: "Design factory" },
];

/** One tab per group, one switch per tool; the URL hash is the tool, so a view can be shared. */
export function LabWorkspace() {
  const tools = useQuery({ queryKey: ["lab-tools"], queryFn: listTools, staleTime: 60_000 });
  const [picked, setPicked] = useState("");
  useEffect(() => {
    const read = () => setPicked(window.location.hash.slice(1));
    read();
    window.addEventListener("hashchange", read);
    return () => window.removeEventListener("hashchange", read);
  }, []);
  const select = (id: string) => {
    setPicked(id);
    history.replaceState(null, "", `#${id}`);
  };

  const own = OWN.some((page) => page.id === picked);
  const designs = useQuery({
    queryKey: ["designs"],
    queryFn: listDesigns,
    staleTime: 60_000,
    enabled: own,
  });
  const design = designs.data?.[0]?.design_id;

  const all = tools.data ?? [];
  const tool = all.find((t) => t.id === picked) ?? all[0];
  const groups = [...new Set(all.map((t) => t.group))];
  const inGroup = all.filter((t) => t.group === tool?.group);

  return (
    <>
      {tool ? (
        <WorkspaceTabs
          title="Test Lab"
          tabs={[...groups.map((g) => ({ id: g, label: g })), ...OWN]}
          value={own ? picked : tool.group}
          onChange={(group) => select(all.find((t) => t.group === group)?.id ?? group)}
        />
      ) : (
        <PageBar title="Test Lab" />
      )}
      <div className="grid content-start gap-3 px-3 pb-3">
        {tools.error && (
          <p role="alert" className="text-xs text-destructive">
            {tools.error.message}
          </p>
        )}
        {picked === BLACK_BOX ? (
          <BlackBoxPanel />
        ) : picked === POINTS_MAP ? (
          design && <PointsMapPanel design={design} />
        ) : picked === FACTORY ? (
          design && <DesignFactoryPanel baseline={design} />
        ) : tool ? (
          <>
            {inGroup.length > 1 && (
              <div className="overflow-x-auto">
                <SegmentedControl
                  label="Tool"
                  options={inGroup.map((t) => ({ value: t.id, label: t.title }))}
                  value={tool.id}
                  onChange={select}
                />
              </div>
            )}
            <ToolView tool={tool} />
          </>
        ) : (
          !tools.error && <Skeleton className="h-64" />
        )}
      </div>
    </>
  );
}
