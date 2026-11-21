import type { ReactNode } from "react";
import { ChevronDown } from "lucide-react";
import { cn } from "../../utils/cn";
import { useStableId } from "../../utils/a11y";
import { focusRingClass } from "../../utils/focus";
import { useControllable } from "../../utils/use-controllable";

export interface AccordionItem {
  id: string;
  title: ReactNode;
  content: ReactNode;
  disabled?: boolean;
}

export type AccordionType = "single" | "multiple";

export interface AccordionProps {
  items: AccordionItem[];
  type?: AccordionType;
  value?: string[];
  defaultValue?: string[];
  onValueChange?: (value: string[]) => void;
  collapsible?: boolean;
  className?: string;
}

export function Accordion({
  items,
  type = "single",
  value,
  defaultValue = [],
  onValueChange,
  collapsible = true,
  className,
}: AccordionProps) {
  const baseId = useStableId("accordion");
  const [openIds, setOpenIds] = useControllable<string[]>({
    value,
    defaultValue,
    onChange: onValueChange,
  });

  const toggleItem = (id: string) => {
    const isOpen = openIds.includes(id);
    if (type === "single") {
      if (isOpen) {
        if (collapsible) setOpenIds([]);
      } else {
        setOpenIds([id]);
      }
      return;
    }

    if (isOpen) {
      setOpenIds(openIds.filter((item) => item !== id));
    } else {
      setOpenIds([...openIds, id]);
    }
  };

  return (
    <div
      className={cn(
        "divide-y divide-border rounded-lg border border-border bg-surface",
        className,
      )}
    >
      {items.map((item) => {
        const isOpen = openIds.includes(item.id);
        const triggerId = `${baseId}-trigger-${item.id}`;
        const panelId = `${baseId}-panel-${item.id}`;

        return (
          <div key={item.id}>
            <h3 className="m-0">
              <button
                id={triggerId}
                type="button"
                disabled={item.disabled}
                aria-expanded={isOpen}
                aria-controls={panelId}
                onClick={() => toggleItem(item.id)}
                className={cn(
                  "flex w-full items-center justify-between gap-3 px-4 py-3 text-left text-sm font-medium text-text transition-colors hover:bg-surface-elevated",
                  "disabled:opacity-50 disabled:pointer-events-none",
                  focusRingClass,
                )}
              >
                <span className="min-w-0 flex-1">{item.title}</span>
                <ChevronDown
                  className={cn(
                    "h-4 w-4 shrink-0 text-text-muted transition-transform duration-fast",
                    isOpen && "rotate-180",
                  )}
                  aria-hidden="true"
                />
              </button>
            </h3>
            <div
              id={panelId}
              role="region"
              aria-labelledby={triggerId}
              hidden={!isOpen}
              className="px-4 pb-3 pt-1 text-sm text-text-muted leading-relaxed"
            >
              {item.content}
            </div>
          </div>
        );
      })}
    </div>
  );
}
