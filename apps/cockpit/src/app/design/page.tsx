import { Suspense } from "react";
import { DesignStudio } from "./DesignStudio";

export const metadata = { title: "Design · Garuda" };

export default function DesignPage() {
  return (
    <Suspense fallback={<div className="h-full animate-pulse bg-surface-2" />}>
      <DesignStudio />
    </Suspense>
  );
}
