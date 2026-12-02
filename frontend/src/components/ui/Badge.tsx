import type { HTMLAttributes } from "react";

import { cn } from "@/lib/utils";

export type BadgeTone = "neutral" | "violet" | "cyan" | "magenta" | "success" | "warning" | "danger" | "info" | "gradient";

const tones: Record<BadgeTone, string> = {
  neutral: "border-[var(--glass-border)] bg-muted text-muted-foreground",
  violet: "border-transparent bg-primary-soft text-violet-ink",
  cyan: "border-transparent bg-teal-soft text-teal",
  magenta: "border-transparent bg-amber-soft text-amber",
  success: "border-transparent bg-success/12 text-success",
  warning: "border-transparent bg-amber-soft text-warning",
  danger: "border-transparent bg-danger/10 text-danger",
  info: "border-transparent bg-info/10 text-info",
  gradient: "border-transparent bg-primary text-primary-foreground",
};

export function Badge({ tone = "neutral", className, ...props }: HTMLAttributes<HTMLSpanElement> & { tone?: BadgeTone }) {
  return (
    <span
      className={cn(
        "inline-flex max-w-full shrink-0 items-center gap-1 rounded-md border [overflow-wrap:anywhere] px-1.5 py-0.5 text-[11px] font-medium leading-4 [&_svg]:size-3",
        tones[tone],
        className,
      )}
      {...props}
    />
  );
}
