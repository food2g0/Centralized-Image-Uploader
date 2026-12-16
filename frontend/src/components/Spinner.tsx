// "Satellite ring" style: a faint guide ring with a solid dot orbiting it.
export function Spinner({ size = 40, className = "" }: { size?: number; className?: string }) {
  const dotSize = Math.max(size * 0.24, 6);
  const borderWidth = Math.max(size * 0.09, 2);

  return (
    <div
      role="status"
      aria-label="Loading"
      className={`relative inline-block shrink-0 ${className}`}
      style={{ width: size, height: size }}
    >
      <div
        className="absolute inset-0 rounded-full border-current opacity-20"
        style={{ borderWidth }}
      />
      <div className="absolute inset-0 animate-spin" style={{ animationDuration: "1s" }}>
        <div
          className="absolute rounded-full bg-current"
          style={{
            width: dotSize,
            height: dotSize,
            top: borderWidth / 2 - dotSize / 2,
            left: "50%",
            marginLeft: -(dotSize / 2),
          }}
        />
      </div>
    </div>
  );
}

export function LoadingBlock({ label = "Loading..." }: { label?: string }) {
  return (
    <div className="flex flex-col items-center justify-center gap-3 py-14 text-slate-400">
      <Spinner size={56} className="text-red-500" />
      <span className="text-sm font-medium">{label}</span>
    </div>
  );
}
