"use client";

import { RunSectionView } from "@/components/RunSectionView";

export default function PathwaysPage() {
  return (
    <RunSectionView
      section="pathways"
      title="Pathway enrichment"
      tableName="pathways"
      rowPath="rows"
      rowHeaders={[
        "pathway_id",
        "pathway_name",
        "p_value",
        "overlap",
        "result_id",
      ]}
    />
  );
}
