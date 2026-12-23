import type { AddPanelOptions } from "dockview-react";

export const TITLES = {
  car: "Car",
  sealed: "Sealed prediction",
  next: "Next run · ORACLE",
  rules: "Rules",
};

export function defaultPanels(width: number): AddPanelOptions[] {
  return Object.entries(TITLES).map(([id, title], index) => ({
    id,
    title,
    component: "cockpit",
    position:
      index === 0
        ? undefined
        : {
            referencePanel: index <= 2 ? "car" : "next",
            direction: index === 2 && width >= 700 ? "right" : "within",
          },
    initialWidth: index === 2 && width >= 700 ? 360 : undefined,
    inactive: index !== 0 && index !== 2,
  }));
}
