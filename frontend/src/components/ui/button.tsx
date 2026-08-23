import * as React from "react";
import { Slot } from "@radix-ui/react-slot";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";

const buttonVariants = cva(
  "inline-flex items-center justify-center gap-s2 whitespace-nowrap rounded-card font-prose text-[15px] font-medium transition-[color,background-color,border-color,box-shadow,filter,transform] duration-fast ease-evalon active:scale-[0.98] disabled:pointer-events-none disabled:opacity-50",
  {
    variants: {
      variant: {
        // Gradient fill (not a flat color) — hover/press use filter+shadow, never a
        // second gradient class, since background-image doesn't cross-fade on
        // transition and would visibly snap. text-txt-inv is required, not
        // stylistic: white text against this gradient measures ~3.7:1 (fails
        // WCAG); txt-inv measures ~5.2–7.0:1 across both gradient stops.
        default:
          "bg-cta text-txt-inv hover:brightness-110 hover:shadow-[0_0_32px_-6px_var(--violet-glow)] active:brightness-95",
        outline: "border border-rule-strong bg-transparent text-txt-hi hover:bg-ink-100",
        ghost: "bg-transparent text-txt-hi hover:bg-ink-100",
      },
      size: {
        default: "h-10 px-s4",
        sm: "h-8 px-s3 text-[13px]",
      },
    },
    defaultVariants: {
      variant: "default",
      size: "default",
    },
  },
);

export interface ButtonProps
  extends React.ButtonHTMLAttributes<HTMLButtonElement>,
    VariantProps<typeof buttonVariants> {
  asChild?: boolean;
}

const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  ({ className, variant, size, asChild = false, ...props }, ref) => {
    const Comp = asChild ? Slot : "button";
    return <Comp className={cn(buttonVariants({ variant, size, className }))} ref={ref} {...props} />;
  },
);
Button.displayName = "Button";

export { Button, buttonVariants };
