import { cva, type VariantProps } from "class-variance-authority";
import { Loader2 } from "lucide-react";
import { Slot } from "radix-ui";
import { forwardRef, type ButtonHTMLAttributes } from "react";

import { MagneticButton } from "@/components/motion/MagneticButton";
import { cn } from "@/lib/utils";

export const buttonVariants = cva(
  "relative inline-flex shrink-0 select-none items-center justify-center gap-2 whitespace-nowrap rounded-lg font-medium transition-[background,box-shadow,color,border-color,opacity] duration-150 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary disabled:pointer-events-none disabled:opacity-50 [&_svg]:pointer-events-none [&_svg]:shrink-0 [&_svg:not([class*='size-'])]:size-4",
  {
    variants: {
      variant: {
        primary: "bg-primary text-primary-foreground shadow-sm hover:bg-[color-mix(in_srgb,var(--primary-base)_88%,black)]",
        secondary: "border border-[var(--line-strong)] bg-surface text-foreground shadow-sm hover:bg-surface-2",
        ghost: "text-muted-foreground hover:bg-muted hover:text-foreground",
        danger: "bg-danger text-white shadow-sm hover:bg-[color-mix(in_srgb,var(--danger)_88%,black)]",
        outline: "border border-[var(--line-strong)] bg-transparent text-foreground hover:bg-surface-2",
        soft: "bg-primary-soft text-violet-ink hover:bg-[color-mix(in_srgb,var(--primary-soft)_80%,var(--primary-base))]",
        link: "h-auto px-0 text-violet-ink underline-offset-4 hover:underline",
      },
      size: {
        sm: "h-8 px-3 text-[13px]",
        md: "h-9 px-3.5 text-sm",
        lg: "h-11 px-5 text-[15px]",
        icon: "size-9",
        "icon-sm": "size-8 rounded-md",
      },
    },
    defaultVariants: { variant: "primary", size: "md" },
  },
);

export interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement>, VariantProps<typeof buttonVariants> {
  asChild?: boolean;
  loading?: boolean;
  /** Lean toward the cursor. On by default for primary buttons. */
  magnetic?: boolean;
}

export const Button = forwardRef<HTMLButtonElement, ButtonProps>(function Button(
  { className, variant, size, asChild, loading, magnetic, disabled, children, ...props },
  ref,
) {
  const Comp = asChild ? Slot.Root : "button";
  const button = (
    <Comp
      ref={ref}
      className={cn(buttonVariants({ variant, size }), variant === "link" && "h-auto px-0", className)}
      disabled={disabled || loading}
      aria-busy={loading || undefined}
      {...props}
    >
      {asChild ? (
        children
      ) : (
        <>
          {loading && <Loader2 className="animate-spin" />}
          {children}
        </>
      )}
    </Comp>
  );
  const isMagnetic = magnetic ?? false;
  if (!isMagnetic) return button;
  // carry width utilities to the wrapper so full-width buttons stay full width
  const widths = (className ?? "").split(/\s+/).filter((c) => /^((sm|md|lg):)?(w-full|w-auto|flex-1)$/.test(c));
  return (
    <MagneticButton disabled={disabled || loading} strength={size === "lg" ? 0.3 : 0.18} className={widths.join(" ") || undefined}>
      {button}
    </MagneticButton>
  );
});

export const IconButton = forwardRef<HTMLButtonElement, ButtonProps & { label: string }>(function IconButton(
  { label, variant = "ghost", size = "icon", ...props },
  ref,
) {
  return <Button ref={ref} variant={variant} size={size} aria-label={label} title={label} magnetic={false} {...props} />;
});
