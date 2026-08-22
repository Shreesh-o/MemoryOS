import { cn } from "@/lib/cn";

type BadgeVariant = "default" | "accent" | "outline" | "solid";

const variants: Record<BadgeVariant, string> = {
  default: "bg-surface-2 text-muted ring-1 ring-inset ring-border",
  accent: "bg-accent-soft text-accent ring-1 ring-inset ring-accent/25",
  outline: "border border-dashed border-border-strong text-muted",
  solid: "bg-accent text-accent-fg",
};

export function Badge({
  variant = "default",
  mono = true,
  className,
  ...props
}: React.HTMLAttributes<HTMLSpanElement> & {
  variant?: BadgeVariant;
  mono?: boolean;
}) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 rounded px-1.5 py-px text-[10px] font-medium",
        mono && "font-mono",
        variants[variant],
        className,
      )}
      {...props}
    />
  );
}