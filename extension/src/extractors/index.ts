// One extractor per text site. Flatfox has none: it goes to Flatty as its link.
import type { SiteKey } from "../sites";
import type { Extraction, Page } from "./common";
import { extractHomegate } from "./homegate";
import { extractImmoscout24 } from "./immoscout24";
import { extractWgzimmer } from "./wgzimmer";

export const EXTRACTORS: Partial<Record<SiteKey, (page: Page) => Extraction>> = {
  homegate: extractHomegate,
  immoscout24: extractImmoscout24,
  wgzimmer: extractWgzimmer,
};
