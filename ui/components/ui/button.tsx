import { cn } from "@/lib/cn";

type ButtonVariant = "primary" | "secondary" | "ghost" | "accent-outline";
type ButtonSize = "sm" | "md" | "icon";

const variants: Record<ButtonVariant, string> = {
  primary:
    "bg-accent text-accent-fg font-semibold hover:bg-accent-strong disabled:bg-surface-2 disabled:text-faint",
  secondary:
    "bg-surface-2 text-foreground ring-1 ring-inset ring-border-strong hover:bg-border",
  ghost: "text-muted hover:bg-surface-2 hover:text-foreground",
  "accent-outline":
    "border border-dashed border-accent/40 bg-accent-soft text-accent hover:border-accent/70 disabled:opacity-50",
};

const sizes: Record<ButtonSize, string> = {
  sm: "h-7 gap-1.5 rounded-md px-2.5 text-xs",
  md: "h-8 gap-2 rounded-lg px-3 text-[13px]",
  icon: "h-8 w-8 rounded-lg",
};

export function Button({
  variant = "secondary",
  size = "md",
  className,
  type = "button",
  ...props
}: React.ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: ButtonVariant;
  size?: ButtonSize;
}) {
  return (
    <button
      type={type}
      className={cn(
        "inline-flex items-center justify-center transition-colors",
        "focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent",
        "disabled:cursor-not-allowed",
        variants[variant],
        sizes[size],
        className,
      )}
      {...props}
    />
  );
}