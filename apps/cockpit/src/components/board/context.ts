import type { DraggableAttributes } from "@dnd-kit/core";
import type { SyntheticListenerMap } from "@dnd-kit/core/dist/hooks/utilities";
import { createContext, useContext } from "react";

/** What a Panel needs to be moved, widened, expanded or hidden. Null outside a Board. */
export interface BoardItemControls {
  title: string;
  span: number;
  expanded: boolean;
  handle: { attributes: DraggableAttributes; listeners: SyntheticListenerMap | undefined };
  onExpand: () => void;
  onSpan: (span: number) => void;
  onHide: () => void;
}

export const BoardItemContext = createContext<BoardItemControls | null>(null);
export const useBoardItem = () => useContext(BoardItemContext);
