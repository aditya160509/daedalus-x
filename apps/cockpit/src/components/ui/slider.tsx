"use client";

import { Slider as SliderPrimitive } from "@base-ui/react/slider";
import type { ComponentProps } from "react";
import { cn } from "@/lib/utils";

type SliderProps = Omit<
  ComponentProps<typeof SliderPrimitive.Root>,
  "value" | "defaultValue" | "onValueChange" | "onValueCommitted"
> & {
  value?: number[];
  defaultValue?: number[];
  onValueChange?: (value: number[]) => void;
  onValueCommit?: (value: number[]) => void;
  "aria-label"?: string;
  size?: "default" | "lg";
};

const toArray = (value: number | readonly number[]) =>
  typeof value === "number" ? [value] : [...value];

/** Single-thumb slider on the shared tokens. Every use here is a continuous scalar input. */
export function Slider({
  className,
  value,
  defaultValue,
  onValueChange,
  onValueCommit,
  size = "default",
  "aria-label": ariaLabel,
  ...props
}: SliderProps) {
  return (
    <SliderPrimitive.Root
      data-slot="slider"
      className={cn("relative flex w-full touch-none items-center select-none", className)}
      value={value}
      defaultValue={defaultValue}
      onValueChange={(next) => onValueChange?.(toArray(next))}
      onValueCommitted={(next) => onValueCommit?.(toArray(next))}
      {...props}
    >
      <SliderPrimitive.Control className="flex w-full items-center py-2">
        <SliderPrimitive.Track
          className={cn(
            "relative w-full grow overflow-hidden rounded-full bg-white/10",
            size === "lg" ? "h-1.5" : "h-1",
          )}
        >
          <SliderPrimitive.Indicator className="absolute h-full bg-brand" />
        </SliderPrimitive.Track>
        <SliderPrimitive.Thumb
          aria-label={ariaLabel}
          className={cn(
            "block cursor-grab rounded-full bg-foreground shadow-sm transition-[box-shadow] outline-none hover:ring-4 hover:ring-white/15 focus-visible:ring-4 focus-visible:ring-ring active:cursor-grabbing disabled:pointer-events-none disabled:opacity-50",
            size === "lg" ? "size-5" : "size-3",
          )}
        />
      </SliderPrimitive.Control>
    </SliderPrimitive.Root>
  );
}
