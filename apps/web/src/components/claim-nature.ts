import type { ClaimNature } from "@hss/contracts";

const LABELS: Record<string, string> = {
  observed: "Observed",
  generated: "Generated",
  inferred: "Inferred",
  external_assertion: "External assertion",
  user_supplied_claim: "User-supplied claim",
};

const TONES: Record<string, string> = {
  observed: "border-emerald-700 bg-emerald-950/40 text-emerald-200",
  generated: "border-amber-700 bg-amber-950/40 text-amber-200",
  inferred: "border-sky-700 bg-sky-950/40 text-sky-200",
  external_assertion: "border-violet-700 bg-violet-950/40 text-violet-200",
  user_supplied_claim: "border-zinc-600 bg-zinc-900 text-zinc-300",
};

export function claimNatureLabel(claimNature: ClaimNature | string): string {
  return LABELS[claimNature] ?? claimNature;
}

export function claimNatureTone(claimNature: ClaimNature | string): string {
  return TONES[claimNature] ?? TONES.user_supplied_claim;
}
