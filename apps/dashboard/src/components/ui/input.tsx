import type { InputHTMLAttributes } from "react";

import { cn } from "../../lib/utils";

export function Input({
  className,
  ...props
}: InputHTMLAttributes<HTMLInputElement>) {
  return (
    <input
      className={cn(
        "h-10 w-full rounded-lg border border-white/10 bg-[#0b111a] px-3 text-sm text-slate-100 outline-none placeholder:text-slate-500 focus-visible:border-emerald-300/50 focus-visible:ring-2 focus-visible:ring-emerald-300/15",
        className,
      )}
      {...props}
    />
  );
}
