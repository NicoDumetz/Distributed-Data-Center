import type { Point } from "./usePackets";

export function Spinner({ point: [x, y], color }: { point: Point; color: string }) {
  return (
    <g transform={`translate(${x} ${y})`} pointerEvents="none">
      <circle r={12} fill="white" stroke="#e2e8f0" strokeWidth={2} />
      <circle r={12} fill="none" stroke={color} strokeWidth={3} strokeLinecap="round" strokeDasharray="45 31" className="origin-center motion-safe:animate-spin" style={{ transformBox: "fill-box" }} />
      <circle r={5} fill={color} />
    </g>
  );
}
