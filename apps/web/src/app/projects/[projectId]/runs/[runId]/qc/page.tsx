"use client";

import { RunSectionView } from "@/components/RunSectionView";

export default function QcPage() {
  return (
    <RunSectionView
      section="qc"
      title="Quality control"
      tableName="qc"
      rowPath="metrics"
      rowHeaders={["metric", "value", "result_id"]}
    />
  );
}
