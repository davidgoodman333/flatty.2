// The tab next to the side panel, and what the extension knows about it (from chrome.storage.session).
import { useEffect, useState } from "react";
import type { Capture, PageState } from "../messages";
import { getCapture, getPageState, keys } from "../storage";

export type ActiveTab = { tabId: number | null; page: PageState | null; capture: Capture | null };

export default function useActiveTab(): ActiveTab {
  const [tabId, setTabId] = useState<number | null>(null);
  const [page, setPage] = useState<PageState | null>(null);
  const [capture, setCapture] = useState<Capture | null>(null);

  useEffect(() => {
    const refresh = () => {
      void chrome.tabs.query({ active: true, currentWindow: true }).then(([tab]) => setTabId(tab?.id ?? null));
    };
    refresh();
    chrome.tabs.onActivated.addListener(refresh);
    return () => chrome.tabs.onActivated.removeListener(refresh);
  }, []);

  useEffect(() => {
    if (tabId === null) return;
    let current = true;
    void Promise.all([getPageState(tabId), getCapture(tabId)]).then(([pageState, captured]) => {
      if (!current) return;
      setPage(pageState);
      setCapture(captured);
    });
    const listener = (changes: Record<string, chrome.storage.StorageChange>, area: string) => {
      if (area !== "session") return;
      if (keys.page(tabId) in changes) setPage((changes[keys.page(tabId)].newValue as PageState | undefined) ?? null);
      if (keys.capture(tabId) in changes) setCapture((changes[keys.capture(tabId)].newValue as Capture | undefined) ?? null);
    };
    chrome.storage.onChanged.addListener(listener);
    return () => {
      current = false;
      chrome.storage.onChanged.removeListener(listener);
    };
  }, [tabId]);

  return { tabId, page, capture };
}
