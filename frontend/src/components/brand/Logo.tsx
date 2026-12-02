import { cn } from "@/lib/utils";

export function LogoMark({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 32 32" fill="none" className={cn("size-8 shrink-0", className)} aria-hidden="true">
      <rect x="1" y="1" width="30" height="30" rx="8" fill="var(--primary-base)" />
      <path d="M16 7 6 12l10 5 8-4v6h2v-7z" fill="#fff" />
      <path d="M10 16.2v3.6c0 1.6 2.7 3 6 3s6-1.4 6-3v-3.6L16 19.2z" fill="#fff" fillOpacity=".75" />
    </svg>
  );
}

export function Logo({ className, compact = false }: { className?: string; compact?: boolean }) {
  return (
    <span className={cn("inline-flex items-center gap-2", className)}>
      <LogoMark className="size-7" />
      {!compact && (
        <span className="leading-none">
          <span className="block text-[15px] font-semibold tracking-tight">ALIP</span>
          <span className="block text-[10.5px] text-muted-foreground">Adaptive Learning</span>
        </span>
      )}
    </span>
  );
}
