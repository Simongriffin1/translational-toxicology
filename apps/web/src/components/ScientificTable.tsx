import type { ReactNode } from "react";
import { ClaimNatureBadge } from "./ClaimNatureBadge";

type Props = {
  headers: string[];
  rows: Array<Record<string, unknown>>;
  caption?: string;
  claimNatureKey?: string;
};

export function ScientificTable({
  headers,
  rows,
  caption,
  claimNatureKey,
}: Props) {
  if (rows.length === 0) {
    return <p className="text-sm text-zinc-500">No rows.</p>;
  }
  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[32rem] border-collapse text-left text-sm">
        {caption ? <caption className="mb-2 text-left text-zinc-400">{caption}</caption> : null}
        <thead>
          <tr className="border-b border-zinc-700 text-zinc-400">
            {headers.map((h) => (
              <th key={h} scope="col" className="px-2 py-2 font-medium">
                {h}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, idx) => (
            <tr key={idx} className="border-b border-zinc-800">
              {headers.map((h) => {
                const value = row[h];
                let cell: ReactNode = value == null ? "—" : String(value);
                if (claimNatureKey && h === claimNatureKey && typeof value === "string") {
                  cell = <ClaimNatureBadge claimNature={value} />;
                }
                return (
                  <td key={h} className="px-2 py-2 align-top">
                    {cell}
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
