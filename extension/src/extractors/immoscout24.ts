// ImmoScout24 listing pages (www.immoscout24.ch/rent/<number>). Same platform as Homegate: see smg.ts.
import type { Extraction, Page } from "./common";
import { extractSmg } from "./smg";

export const extractImmoscout24 = (page: Page): Extraction => extractSmg(page, "ImmoScout24");
