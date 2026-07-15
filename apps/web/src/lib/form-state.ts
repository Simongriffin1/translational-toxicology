export type UiKind = "idle" | "loading" | "ok" | "error" | "empty";

export type UiEvent = "submit" | "success" | "error" | "reset" | "empty";

export function nextUiState(current: UiKind, event: UiEvent): UiKind {
  if (event === "reset") return "idle";
  if (event === "submit") return "loading";
  if (event === "success") return "ok";
  if (event === "error") return "error";
  if (event === "empty") return "empty";
  return current;
}
