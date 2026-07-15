"use client";

import { useEffect, useState } from "react";
import { getApiBase } from "@/lib/dev-auth";

/** Visible when AUTH_MODE=DEVELOPMENT — never hide in production builds using DEV auth. */
export function DevelopmentAuthBanner() {
  const [show, setShow] = useState(false);
  useEffect(() => {
    void fetch(`${getApiBase()}/auth/mode`)
      .then((r) => r.json())
      .then((data: { development_banner?: boolean }) => {
        setShow(Boolean(data.development_banner));
      })
      .catch(() => setShow(false));
  }, []);
  if (!show) return null;
  return (
    <div
      className="border-b border-amber-700 bg-amber-950 px-4 py-2 text-center text-xs text-amber-100"
      data-testid="dev-auth-banner"
    >
      DEVELOPMENT authentication — not a production identity provider session.
    </div>
  );
}
