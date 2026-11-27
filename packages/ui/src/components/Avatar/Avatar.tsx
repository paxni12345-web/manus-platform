"use client";

import { useEffect, useState, type HTMLAttributes } from "react";
import { User } from "lucide-react";
import { cn } from "../../utils/cn";

export type AvatarSize = "xs" | "sm" | "md" | "lg" | "xl";
export type AvatarStatus = "online" | "offline" | "busy" | "away";

export interface AvatarProps extends HTMLAttributes<HTMLDivElement> {
  src?: string;
  alt?: string;
  name?: string;
  size?: AvatarSize;
  status?: AvatarStatus;
}

const SIZE_CLASSES: Record<AvatarSize, string> = {
  xs: "h-6 w-6 text-[10px]",
  sm: "h-8 w-8 text-xs",
  md: "h-10 w-10 text-sm",
  lg: "h-12 w-12 text-base",
  xl: "h-16 w-16 text-lg",
};

const STATUS_CLASSES: Record<AvatarStatus, string> = {
  online: "bg-success",
  offline: "bg-text-muted",
  busy: "bg-danger",
  away: "bg-warning",
};

function firstGrapheme(word: string): string {
  if (typeof Intl !== "undefined" && "Segmenter" in Intl) {
    const segmenter = new Intl.Segmenter("th", { granularity: "grapheme" });
    for (const seg of segmenter.segment(word)) {
      return seg.segment;
    }
  }
  return Array.from(word)[0] ?? "";
}

export function getInitials(name: string): string {
  const parts = name.trim().split(/\s+/).filter(Boolean);
  if (parts.length === 0) return "";
  const first = firstGrapheme(parts[0] ?? "");
  if (parts.length === 1) return first.toUpperCase();
  const last = firstGrapheme(parts[parts.length - 1] ?? "");
  return `${first}${last}`.toUpperCase();
}

export function Avatar({
  src,
  alt,
  name,
  size = "md",
  status,
  className,
  ...rest
}: AvatarProps) {
  const [imgError, setImgError] = useState(false);

  useEffect(() => {
    setImgError(false);
  }, [src]);

  const showImage = Boolean(src) && !imgError;
  const initials = name ? getInitials(name) : "";
  const label = alt ?? name;

  return (
    <div
      className={cn(
        "relative inline-flex shrink-0 items-center justify-center rounded-full bg-surface-elevated border border-border text-text font-medium select-none",
        SIZE_CLASSES[size],
        className,
      )}
      {...rest}
    >
      {showImage ? (
        <img
          src={src}
          alt={label ?? ""}
          onError={() => setImgError(true)}
          className="h-full w-full rounded-full object-cover"
        />
      ) : initials ? (
        <span
          role={label ? "img" : undefined}
          aria-label={label}
          aria-hidden={!label || undefined}
          className="leading-none"
        >
          {initials}
        </span>
      ) : (
        <User
          className="h-1/2 w-1/2 text-text-muted"
          aria-hidden={!label || undefined}
          aria-label={label}
        />
      )}
      {status && (
        <span
          role="status"
          aria-label={status}
          className={cn(
            "absolute bottom-0 right-0 h-2.5 w-2.5 rounded-full ring-2 ring-bg",
            STATUS_CLASSES[status],
          )}
        />
      )}
    </div>
  );
}
