"use client";

import { useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { ToolView } from "@/components/lab/ToolView";
import { PageBar, WorkspaceTabs } from "@/components/shell/WorkspaceTabs";
import { SegmentedControl, Skeleton } from "@/components/ui/primitives";
import { listTools } from "@/lib/api/lab";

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

  const all = tools.data ?? [];
  const tool = all.find((t) => t.id === picked) ?? all[0];
  const groups = [...new Set(all.map((t) => t.group))];
  const inGroup = all.filter((t) => t.group === tool?.group);

  return (
    <>
      {tool ? (
        <WorkspaceTabs
          title="Test Lab"
          tabs={groups.map((g) => ({ id: g, label: g }))}
          value={tool.group}
          onChange={(group) => select(all.find((t) => t.group === group)?.id ?? "")}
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
        {tool ? (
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
