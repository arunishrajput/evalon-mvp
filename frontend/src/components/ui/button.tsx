import * as React from "react";
import { Slot } from "@radix-ui/react-slot";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";

const buttonVariants = cva(
  "inline-flex items-center justify-center gap-s2 whitespace-nowrap rounded-chip font-prose text-[15px] font-semibold transition-[color,background-color,border-color,box-shadow,filter,transform] duration-base ease-evalon active:scale-[0.97] disabled:pointer-events-none disabled:opacity-50",
  {
    variants: {
      // Gradient fill (not a flat color) — hover/press use filter+shadow, never a
      // second gradient class, since background-image doesn't cross-fade on
      // transition and would visibly snap. text-txt-inv is required, not
      // stylistic: white text against this gradient measures ~3.7:1 (fails
      // WCAG); txt-inv measures ~5.2–7.0:1 across both gradient stops.
      variant: {
        default:
          "bg-cta text-txt-inv shadow-[4px_4px_0_0_var(--pop2-glow)] hover:-translate-y-0.5 hover:-translate-x-0.5 hover:shadow-[7px_7px_0_0_var(--pop2-glow)] hover:brightness-110 active:translate-x-0 active:translate-y-0 active:shadow-[2px_2px_0_0_var(--pop2-glow)] active:brightness-95",
        outline:
          "border-2 border-rule-strong bg-transparent text-txt-hi hover:border-pop hover:bg-ink-100 hover:-translate-y-0.5",
        ghost: "bg-transparent text-txt-hi hover:bg-ink-100 hover:text-pop",
      },
      size: {
        default: "h-11 px-s5",
        sm: "h-9 px-s4 text-[13px]",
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
