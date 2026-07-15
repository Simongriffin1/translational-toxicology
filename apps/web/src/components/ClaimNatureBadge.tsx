import type { ClaimNature } from "@hss/contracts";
import { claimNatureLabel, claimNatureTone } from "./claim-nature";

type Props = {
  claimNature: ClaimNature | string;
};

export function ClaimNatureBadge({ claimNature }: Props) {
  const tone = claimNatureTone(claimNature);
  const label = claimNatureLabel(claimNature);
  return (
    <span
      className={`inline-flex items-center rounded border px-2 py-0.5 text-xs font-medium ${tone}`}
      data-testid="claim-nature-badge"
      data-claim-nature={claimNature}
    >
      {label}
    </span>
  );
}
