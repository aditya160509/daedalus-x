import { cn } from "@/lib/utils";

type Tone = "default" | "ok" | "risk" | "danger";
const TONE: Record<Tone, string> = {
  default: "",
  ok: "text-ok",
  risk: "text-risk",
  danger: "text-destructive",
};
const SIZE = {
  sm: "text-xl",
  md: "text-[1.75rem]",
  lg: "text-[2.75rem] sm:text-[3.5rem]",
};

/** One number inside a panel: label, figure, unit. Metric is the stand-alone tile version. */
export function Stat({
  label,
  value,
  unit,
  hint,
  tone = "default",
  size = "md",
  className,
}: {
  label: React.ReactNode;
  value: React.ReactNode;
  unit?: string;
  hint?: React.ReactNode;
  tone?: Tone;
  size?: keyof typeof SIZE;
  className?: string;
}) {
  return (
    <div className={cn("min-w-0", className)}>
      <div className="text-xs text-muted-foreground">{label}</div>
      <div className="mt-1.5 flex flex-wrap items-baseline gap-x-1.5">
        <span className={cn("figure leading-none font-semibold", SIZE[size], TONE[tone])}>
          {value}
        </span>
        {unit && <span className="text-xs text-muted-foreground">{unit}</span>}
      </div>
      {hint && <div className="mt-1.5 text-xs text-text-3">{hint}</div>}
    </div>
  );
}

/** Stats side by side, wrapping before they collide. */
export function StatRow({
  children,
  className,
}: {
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <div
      className={cn(
        "grid grid-cols-[repeat(auto-fit,minmax(8.5rem,1fr))] gap-x-6 gap-y-5",
        className,
      )}
    >
      {children}
    </div>
  );
}
