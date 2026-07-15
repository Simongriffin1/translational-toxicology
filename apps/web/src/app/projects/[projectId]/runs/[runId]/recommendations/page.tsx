"use client";

import { RunSectionView } from "@/components/RunSectionView";

export default function RecommendationsPage() {
  return (
    <RunSectionView
      section="recommendations"
      title="Experiment recommendations"
      tableName="recommendations"
      rowPath="ranked"
      rowHeaders={["rank", "experiment", "rationale", "result_id"]}
    />
  );
}
