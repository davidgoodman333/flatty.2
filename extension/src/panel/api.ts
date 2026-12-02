// The side panel's way to the Flatty back-end: every call goes through the service worker.
import type { ApiFailure, ApiMessage, ApiRequest, ApiResponse, ApiResults } from "../messages";

export class FlattyError extends Error {
  constructor(public failure: ApiFailure) {
    super(failure.message);
  }
}

export async function api<K extends ApiRequest["op"]>(request: Extract<ApiRequest, { op: K }>): Promise<ApiResults[K]> {
  const message: ApiMessage = { type: "flatty:api", request };
  const response = (await chrome.runtime.sendMessage(message)) as ApiResponse<ApiResults[K]> | undefined;
  if (!response) throw new FlattyError({ kind: "unreachable", base: "", message: "The extension's background part didn't answer. Reload the extension." });
  if (!response.ok) throw new FlattyError(response.error);
  return response.data;
}

export const failureOf = (error: unknown): ApiFailure =>
  error instanceof FlattyError ? error.failure : { kind: "unreachable", base: "", message: error instanceof Error ? error.message : String(error) };
