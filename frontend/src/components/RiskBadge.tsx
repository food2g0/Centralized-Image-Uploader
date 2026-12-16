import { RISK_LEVEL_OPTIONS, type RiskLevel } from "../lib/api";
import { Badge } from "./ui";

export function RiskBadge({ level }: { level: RiskLevel }) {
  const opt = RISK_LEVEL_OPTIONS.find((o) => o.value === level);
  if (!opt) return null;
  return <Badge tone={opt.tone}>{opt.label}</Badge>;
}
