import type { HTMLAttributes } from "react";

import { cn } from "../../lib/utils";

const tones = {
  neutral: "border-white/10 bg-white/[0.04] text-slate-300",
  green: "border-emerald-300/20 bg-emerald-300/10 text-emerald-200",
  blue: "border-blue-300/20 bg-blue-300/10 text-blue-200",
  amber: "border-amber-300/20 bg-amber-300/10 text-amber-100",
  red: "border-rose-300/20 bg-rose-300/10 text-rose-200",
};

export function Badge({
  className,
  tone = "neutral",
  ...props
}: HTMLAttributes<HTMLSpanElement> & { tone?: keyof typeof tones }) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-md border px-2 py-1 text-[10px] font-semibold uppercase tracking-[0.12em]",
        tones[tone],
        className,
      )}
      {...props}
    />
  );
}
