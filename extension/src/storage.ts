// Where the extension keeps things. Never chrome.storage.sync: that would copy them to Google's servers.
//   local   (this computer): the settings and the student's profile;
//   session (memory only, gone when Chrome quits): per tab, whether it shows a listing and what the
//           student asked Flatty to check. Listing text never goes to disk this way.
import type { Profile } from "../../src/api";
import { DEFAULT_BACKEND, type BackendKey } from "./config";
import type { Capture, PageState } from "./messages";

export type Settings = { backend: BackendKey };

export const keys = {
  settings: "settings",
  profile: "profile",
  page: (tabId: number) => `page:${tabId}`,
  capture: (tabId: number) => `capture:${tabId}`,
};

export async function getSettings(): Promise<Settings> {
  const items = await chrome.storage.local.get(keys.settings);
  return { backend: DEFAULT_BACKEND, ...(items[keys.settings] as Partial<Settings> | undefined) };
}

export const saveSettings = (settings: Settings) => chrome.storage.local.set({ [keys.settings]: settings });

export async function getLocalProfile(): Promise<Profile | null> {
  return ((await chrome.storage.local.get(keys.profile))[keys.profile] as Profile | undefined) ?? null;
}

export const saveLocalProfile = (profile: Profile) => chrome.storage.local.set({ [keys.profile]: profile });

export async function getPageState(tabId: number): Promise<PageState | null> {
  return ((await chrome.storage.session.get(keys.page(tabId)))[keys.page(tabId)] as PageState | undefined) ?? null;
}

export async function getCapture(tabId: number): Promise<Capture | null> {
  return ((await chrome.storage.session.get(keys.capture(tabId)))[keys.capture(tabId)] as Capture | undefined) ?? null;
}

export const saveCapture = (tabId: number, capture: Capture) => chrome.storage.session.set({ [keys.capture(tabId)]: capture });
