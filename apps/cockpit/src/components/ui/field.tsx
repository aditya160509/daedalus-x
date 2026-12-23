import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

/** Label above one control, with an optional hint below. Wraps the control, so no id is needed. */
export function Field({
  label,
  hint,
  children,
  className,
}: {
  label: ReactNode;
  hint?: ReactNode;
  children: ReactNode;
  className?: string;
}) {
  return (
    <label className={cn("grid min-w-0 content-start gap-1.5 text-xs text-text-2", className)}>
      {label}
      {children}
      {hint && <span className="text-text-3">{hint}</span>}
    </label>
  );
}

export const selectClass = "h-8 w-full min-w-0 px-2.5 text-sm text-foreground";
