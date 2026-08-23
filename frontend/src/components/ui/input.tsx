import * as React from "react";
import { cn } from "@/lib/utils";

const Input = React.forwardRef<HTMLInputElement, React.InputHTMLAttributes<HTMLInputElement>>(
  ({ className, type, ...props }, ref) => (
    <input
      type={type}
      ref={ref}
      className={cn(
        "flex h-11 w-full rounded-2xl border-2 border-rule bg-ink-50 px-s4 font-prose text-[15px] text-txt-hi placeholder:text-txt-lo transition-colors duration-base ease-evalon",
        "hover:border-rule-strong focus-visible:outline-none focus-visible:border-pop focus-visible:ring-2 focus-visible:ring-pop-wash",
        "disabled:cursor-not-allowed disabled:opacity-50",
        className,
      )}
      {...props}
    />
  ),
);
Input.displayName = "Input";

export { Input };
