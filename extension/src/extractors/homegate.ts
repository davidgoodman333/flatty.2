// Homegate listing pages (www.homegate.ch/rent/<number>). Same platform as ImmoScout24: see smg.ts.
import type { Extraction, Page } from "./common";
import { extractSmg } from "./smg";

export const extractHomegate = (page: Page): Extraction => extractSmg(page, "Homegate");
