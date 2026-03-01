"use client";

import * as React from "react";
import { useVirtualizer } from "@tanstack/react-virtual";
import { cn } from "@/lib/utils";

export interface VirtualListProps<T> {
  items: T[];
  /** Estimated row height in px; 28 is the default per C6.W4.T1 spec. */
  estimateSize?: () => number;
  renderItem: (item: T, index: number, isSelected: boolean) => React.ReactNode;
  selectedIndex?: number;
  onSelectIndex?: (index: number) => void;
  className?: string;
  /** Scroll container height; defaults to 'h-full' (parent must set a height). */
  containerClassName?: string;
  overscan?: number;
}

/** Reusable virtualized list using @tanstack/react-virtual. Pure row rendering. */
export function VirtualList<T>({
  items,
  estimateSize = () => 28,
  renderItem,
  selectedIndex = -1,
  onSelectIndex,
  className,
  containerClassName,
  overscan = 10,
}: VirtualListProps<T>) {
  const parentRef = React.useRef<HTMLDivElement>(null);

  const virtualizer = useVirtualizer({
    count: items.length,
    getScrollElement: () => parentRef.current,
    estimateSize,
    overscan,
  });

  // Scroll to selected item when selectedIndex changes externally
  React.useEffect(() => {
    if (selectedIndex >= 0) {
      virtualizer.scrollToIndex(selectedIndex, { align: "auto" });
    }
  }, [selectedIndex, virtualizer]);

  return (
    <div
      ref={parentRef}
      className={cn("overflow-y-auto", containerClassName)}
    >
      <div
        style={{ height: `${virtualizer.getTotalSize()}px`, position: "relative" }}
        className={className}
      >
        {virtualizer.getVirtualItems().map((vItem) => (
          <div
            key={vItem.key}
            data-index={vItem.index}
            ref={virtualizer.measureElement}
            style={{
              position: "absolute",
              top: 0,
              left: 0,
              width: "100%",
              transform: `translateY(${vItem.start}px)`,
            }}
            onClick={() => onSelectIndex?.(vItem.index)}
          >
            {renderItem(items[vItem.index]!, vItem.index, vItem.index === selectedIndex)}
          </div>
        ))}
      </div>
    </div>
  );
}
