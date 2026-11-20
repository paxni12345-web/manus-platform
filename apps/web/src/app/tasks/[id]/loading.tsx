/**
 * Loading skeleton boundary for the two-pane task execution workspace (`/tasks/[id]`).
 *
 * Purpose: Provide accessible pulse-animated placeholders while initial task details load.
 * Constraints: Zero `any`, obeys prefers-reduced-motion via Skeleton primitive, < 50 LOC.
 */

import { Skeleton } from "@/components/ui/Skeleton";

/** Accessible two-pane loading skeleton matching desktop Chat+Plan and Computer panes. */
export default function TaskWorkspaceLoading() {
  return (
    <div
      role="status"
      aria-busy="true"
      aria-label="Loading task workspace"
      className="grid h-full grid-cols-1 gap-4 p-4 lg:grid-cols-12"
    >
      <div className="flex flex-col gap-3 lg:col-span-5">
        <Skeleton variant="rect" height={72} />
        <Skeleton variant="rect" height={220} />
        <Skeleton variant="text" lines={3} />
        <Skeleton variant="rect" height={96} className="mt-auto" />
      </div>

      <div className="hidden flex-col gap-3 lg:col-span-7 lg:flex">
        <Skeleton variant="rect" height={44} />
        <Skeleton variant="rect" height={420} className="flex-1" />
      </div>
    </div>
  );
}
