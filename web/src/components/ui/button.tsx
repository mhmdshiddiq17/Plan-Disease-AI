import * as React from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { Slot } from "radix-ui";
import { cn } from "@/lib/utils";

const buttonVariants = cva(
  "inline-flex items-center justify-center gap-2 whitespace-nowrap rounded-[var(--radius-button)] border text-[var(--text-body-sm)] font-medium transition-all outline-none focus-visible:ring-2 focus-visible:ring-[var(--color-cloud-mist)] disabled:pointer-events-none disabled:opacity-55 [&_svg]:pointer-events-none [&_svg]:shrink-0",
  {
    variants: {
      variant: {
        default:
          "border-transparent bg-[var(--color-action-red)] text-[var(--color-canvas-white)] hover:brightness-95 hover:shadow-[var(--shadow-md)]",
        secondary:
          "border-transparent bg-[#324994] bg-[image:var(--gradient-action-blue-gradient)] text-[var(--color-canvas-white)] hover:brightness-95 hover:shadow-[var(--shadow-md)]",
        outline:
          "border-[var(--color-border-light)] bg-transparent text-[var(--color-graphite-black)] hover:bg-[var(--color-surface-frost)]",
        ghost:
          "border-[var(--color-cloud-mist)] bg-transparent text-[var(--color-storm-gray)] hover:bg-[var(--color-surface-frost)] hover:text-[var(--color-graphite-black)]",
        destructive:
          "border-transparent bg-[var(--color-action-red)] text-[var(--color-canvas-white)] hover:brightness-95 hover:shadow-[var(--shadow-md)]",
        link: "border-transparent bg-transparent px-0 text-[var(--color-action-red)] underline-offset-4 hover:underline",
      },
      size: {
        default: "h-10 px-3 py-2",
        sm: "h-9 px-3 py-2",
        lg: "h-11 px-4 py-2",
        "icon-sm": "size-8 p-0",
        icon: "size-9 p-0",
      },
    },
    defaultVariants: {
      variant: "default",
      size: "default",
    },
  }
);

function Button({
  className,
  variant,
  size,
  asChild = false,
  ...props
}: React.ComponentProps<"button"> &
  VariantProps<typeof buttonVariants> & {
    asChild?: boolean;
  }) {
  const Comp = asChild ? Slot.Root : "button";

  return (
    <Comp
      data-slot="button"
      className={cn(buttonVariants({ variant, size, className }))}
      {...props}
    />
  );
}

export { Button, buttonVariants };
