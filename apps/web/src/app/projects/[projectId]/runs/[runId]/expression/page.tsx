"use client";

import { RunSectionView } from "@/components/RunSectionView";

export default function ExpressionPage() {
  return (
    <RunSectionView
      section="expression"
      title="Differential expression"
      tableName="expression"
      rowPath="genes"
      rowHeaders={[
        "gene_id",
        "log2_fc",
        "p_value",
        "adj_p_value",
        "claim_nature",
        "result_id",
      ]}
      claimNatureKey="claim_nature"
    />
  );
}
