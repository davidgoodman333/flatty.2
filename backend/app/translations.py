"""Comprehensive dictionary and translation engine for Swiss rental property listings.

Focuses on translating German (and French) rental terms to natural English,
handling fractions (2 1/2, 4 ½), Swiss abbreviations (ZW, Whg, Zi, NK, OG, EFH),
compound words (Altbauwohnung, Gartenwohnung, Traumwohnung, Einfamilienhaus),
Bernese dialect (Breitsch, Fischermätteli), and real-estate marketing phrases.
"""

import json
import re
from pathlib import Path

# Pre-compiled regex patterns for fractions and room numbers
FRACTIONS = [
    (r"\b(\d+)\s+[1½]/2\b", r"\1.5"),
    (r"\b(\d+)\s*½\b", r"\1.5"),
    (r"\b(\d+),5\b", r"\1.5"),
    (r"\b[1½]/2\b", "0.5"),
    (r"\b½\b", "0.5"),
]

# Standard abbreviations in Swiss property listings
ABBREVIATIONS = [
    # Room/Apartment abbreviations
    (r"(\d+(?:\.5)?)\s*[- ]*(?:zi(?:mmer)?[- ]*whg\.?|ziwhg\.?|zw\b)\b", r"\1-room apartment"),
    (r"(\d+(?:\.5)?)\s*[- ]*(?:zi\.?|zi[- ]|zi\b)(?!mmer)\b", r"\1-room"),
    (r"(\d+(?:\.5)?)\s*[- ]*zimmerwohnung(?:en)?\b", r"\1-room apartment"),
    (r"(\d+(?:\.5)?)\s*[- ]*zimmer[- ]*wohnung(?:en)?\b", r"\1-room apartment"),
    (r"(\d+(?:\.5)?)\s*[- ]*zimmer[- ]*dachwohnung\b", r"\1-room top-floor apartment"),
    (r"(\d+(?:\.5)?)\s*[- ]*zimmer[- ]*attikawohnung\b", r"\1-room penthouse apartment"),
    (r"(\d+(?:\.5)?)\s*[- ]*zimmer[- ]*gartenwohnung\b", r"\1-room garden apartment"),
    (r"(\d+(?:\.5)?)\s*[- ]*zimmer[- ]*maisonettewohnung\b", r"\1-room duplex apartment"),
    (r"(\d+(?:\.5)?)\s*[- ]*zimmer[- ]*maisonette\b", r"\1-room duplex apartment"),
    (r"(\d+(?:\.5)?)\s*[- ]*zimmer[- ]*loft(?:wohnung)?\b", r"\1-room loft apartment"),
    (r"(\d+(?:\.5)?)\s*[- ]*zimmer[- ]*altbauwohnung\b", r"\1-room period apartment"),
    (r"(\d+(?:\.5)?)\s*[- ]*zimmer[- ]*neubauwohnung\b", r"\1-room new-build apartment"),
    (r"(\d+(?:\.5)?)\s*[- ]*zimmer[- ]*altstadtwohnung\b", r"\1-room Old Town apartment"),
    (r"(\d+(?:\.5)?)\s*[- ]*zimmer[- ]*einfamilienhaus\b", r"\1-room detached house"),
    (r"(\d+(?:\.5)?)\s*[- ]*zimmer[- ]*familienwohnung\b", r"\1-room family apartment"),
    (r"(\d+(?:\.5)?)\s*[- ]*zimmer\b", r"\1-room"),
    (r"(\d+(?:\.5)?)\s*[- ]*zi[- ]*haus\b", r"\1-room house"),
    (r"(\d+(?:\.5)?)\s*[- ]*zimmer[- ]*haus\b", r"\1-room house"),
    (r"\bwhg\.?\b", "apartment"),
    (r"\bwg[- ]?zi\.?\b", "room in shared flat"),
    (r"\bwg[- ]?zimmer\b", "room in shared flat"),
    (r"\b3er[- ]mädels[- ]wg\b", "3-person female shared flat"),
    (r"\b(\d+)er[- ]mädels[- ]wg\b", r"\1-person female shared flat"),
    (r"\bmädels[- ]wg\b", "female shared flat"),
    (r"\bfrauen[- ]wg\b", "female shared flat"),
    (r"\bmänner[- ]wg\b", "male shared flat"),
    (r"\bjungs[- ]wg\b", "male shared flat"),
    (r"\b3er[- ]wg\b", "3-person shared flat"),
    (r"\b(\d+)er[- ]wg\b", r"\1-person shared flat"),
    (r"\bstudenten[- ]wg\b", "student shared flat"),
    (r"\bwohngemeinschaft\b", "shared flat"),
    (r"\bwg\b", "shared flat"),
    (r"\befh\b", "detached house"),
    (r"\bmfh\b", "apartment building"),
    # Floors and orientations
    (r"\b1\.\s*(?:og|stock)\b", "1st floor"),
    (r"\b2\.\s*(?:og|stock)\b", "2nd floor"),
    (r"\b3\.\s*(?:og|stock)\b", "3rd floor"),
    (r"\b4\.\s*(?:og|stock)\b", "4th floor"),
    (r"\b5\.\s*(?:og|stock)\b", "5th floor"),
    (r"\b6\.\s*(?:og|stock)\b", "6th floor"),
    (r"\b(\d+)\.\s*(?:og|stock)\b", r"\1th floor"),
    (r"\bobergeschoss\b", "upper floor"),
    (r"\berdgeschoss\b", "ground floor"),
    (r"\bdachstock\b", "attic"),
    (r"\bdachraum\b", "attic space"),
    (r"\beg\b", "ground floor"),
    (r"\bug\b", "basement"),
    (r"\bhp\b", "raised ground floor"),
    (r"\bhochparterre\b", "raised ground floor"),
    (r"\bparterre\b", "ground floor"),
    (r"\blinks\b", "left"),
    (r"\brechts\b", "right"),
    (r"\bmitte\b", "middle"),
    # Price and area
    (r"\bpreis ohne nk\b", "price excl. utilities"),
    (r"\bohne nk\b", "excl. utilities"),
    (r"\binkl\.?\s*nk\b", "incl. utilities"),
    (r"\binkl\.?\s*nebenkosten\b", "incl. utilities"),
    (r"\bexkl\.?\s*nk\b", "excl. utilities"),
    (r"\bexkl\.?\s*nebenkosten\b", "excl. utilities"),
    (r"\bà\s*(\d+)\s*m[2²]\b", r"(\1 m²)"),
    (r"\bmit\s*(\d+)\s*m[2²]\b", r"with \1 m²"),
]

# High-priority multi-word phrases (matched first, case-insensitive)
HOT_PHRASES = [
    # Marketing and headlines
    (r"\bhier könnte ihr wohntraum in erfüllung gehen\b", "your dream home could come true here"),
    (r"\bhier endet die wohnungssuche\b", "your apartment search ends here"),
    (r"\bfür schnell entschlossene\b", "for quick decision-makers"),
    (r"\bgleich zwei (\d+[- ]zimmer[- ]wohnungen) verfügbar\b", r"two \1 available"),
    (r"\büber die weihnachts[- ] und winterzeit\b", "over the Christmas and winter period"),
    (r"\büber weihnachten\b", "over Christmas"),
    (r"\bunkomplizierte wohlfühl[- ]wg\b", "relaxed cosy shared flat"),
    (r"\bheute einziehen\b", "move in today"),
    (r"\bihr neues zuhause wartet\b", "your new home awaits"),
    (r"\bihr neues zuhause\b", "your new home"),
    (r"\bneues zuhause\b", "new home"),
    (r"\bzuhause wartet\b", "home awaits"),
    (r"\bzuhause\b", "home"),
    (r"\bwohnen an familienfreundlicher lage\b", "living in a family-friendly location"),
    (r"\bwohnen an bester lage\b", "living in a prime location"),
    (r"\bwohnen an ruhiger lage\b", "living in a quiet location"),
    (r"\bwohnen an zentraler lage\b", "living in a central location"),
    (r"\bwohnen an der aare\b", "living by the Aare river"),
    (r"\bwohnen direkt an der aare\b", "living directly by the Aare river"),
    (r"\bwohnen im beliebten\b", "living in the popular"),
    (r"\bwohnen im zentrum\b", "living in the city centre"),
    (r"\bwohnen im stadtzentrum\b", "living in the city centre"),
    (r"\bwohnen mitten im herzen von bern\b", "living right in the heart of Bern"),
    (r"\bwohnen mitten im herzen von\b", "living right in the heart of"),
    (r"\bwohnen mitten in\b", "living right in"),
    (r"\bwohnen im herzen von bern\b", "living in the heart of Bern"),
    (r"\bwohnen im herzen von\b", "living in the heart of"),
    (r"\bwohnen am fuss vom gurten\b", "living at the foot of the Gurten"),
    (r"\bwohnen am fuss des gurtens\b", "living at the foot of the Gurten"),
    (r"\bwohnen über bern\b", "living above Bern"),
    (r"\bwohnen mit aussicht\b", "living with a view"),
    (r"\bwohnen mit weitsicht\b", "living with panoramic view"),
    (r"\bwohnen mit sicht ins grüne\b", "living with view of greenery"),
    (r"\bwohnen im grünen\b", "living surrounded by greenery"),
    (r"\bwohnen mit ferienfeeling\b", "living with holiday vibes"),
    (r"\bgemütlich wohnen\b", "cosy living"),
    (r"\bgrosszügig wohnen\b", "spacious living"),
    (r"\bzentrales wohnen\b", "central living"),
    (r"\burban und ruhig wohnen\b", "urban and quiet living"),
    (r"\burbanes wohnen\b", "urban living"),
    (r"\bmodern und zentral wohnen\b", "modern and central living"),
    (r"\bzweckmässig wohnen\b", "functional living"),
    (r"\bselbstständiges wohnen\b", "independent living"),
    (r"\bnachhaltig wohnen\b", "sustainable living"),
    (r"\bmodernes wohnen\b", "modern living"),
    (r"\bschönes wohnen\b", "beautiful living"),
    (r"\bfamilienfreundliches wohnen\b", "family-friendly living"),
    (r"\belegantes wohnen\b", "elegant living"),
    (r"\bwohnen in der\b", "living in"),
    (r"\bwohnen im\b", "living in"),
    (r"\bwohnen in\b", "living in"),
    (r"\bwohnen am\b", "living at"),
    (r"\bwohnen an\b", "living at"),
    (r"\bwohnen mit\b", "living with"),
    (r"\bwohnen\b", "living"),
    (r"\bkultiger wohnparkspirit\b", "iconic residential park lifestyle"),
    (r"\bbijou im dachgeschoss\b", "gem in the attic"),
    (r"\bkleines bijou\b", "little gem"),
    (r"\bbijou\b", "gem"),
    (r"\bbijoux\b", "gems"),
    # Subletting, flatmates and tenancy
    (r"\bmitbewohner[/:]*in\s*gesucht\b", "flatmate wanted"),
    (r"\bmitbewohnerin\s*gesucht\b", "flatmate wanted"),
    (r"\bmitbewohner\s*gesucht\b", "flatmate wanted"),
    (r"\bmitbewohner[/:]*in\b", "flatmate"),
    (r"\bmitbewohnerin\b", "female flatmate"),
    (r"\bmitbewohner\b", "flatmate"),
    (r"\bnachmieter[/:]*in\s*gesucht\b", "replacement tenant wanted"),
    (r"\bnachmieterin\s*gesucht\b", "replacement tenant wanted"),
    (r"\bnachmieter\s*gesucht\b", "replacement tenant wanted"),
    (r"\bnachmieterschaft\s*gesucht\b", "replacement tenant wanted"),
    (r"\bnachmieter[/:]*in per sofort gesucht\b", "replacement tenant wanted immediately"),
    (r"\bnachmieterin per sofort gesucht\b", "replacement tenant wanted immediately"),
    (r"\bnachmieter per sofort gesucht\b", "replacement tenant wanted immediately"),
    (r"\bnachmieter[/:]*in per\b", "replacement tenant from"),
    (r"\bnachmieter[/:]*in ab\b", "replacement tenant from"),
    (r"\bnachmieter\b", "replacement tenant"),
    (r"\bnachmieterin\b", "replacement tenant"),
    (r"\bsuche nachmieter\b", "seeking replacement tenant"),
    (r"\bsucht nachmieter\b", "seeking replacement tenant"),
    (r"\bwir suchen genau sie\b", "we are looking for you"),
    (r"\bich suche\b", "I am looking for"),
    (r"\bsuche\b", "wanted"),
    (r"\bsucht\b", "wanted"),
    (r"\bgesucht\b", "wanted"),
    (r"\bzur untermiete\b", "for sublet"),
    (r"\bzur zwischenmiete\b", "for interim rent"),
    (r"\buntermiete oder nachmiete\b", "sublet or follow-up tenancy"),
    (r"\buntermiete\b", "sublet"),
    (r"\bzwischenmiete\b", "interim rent"),
    (r"\buntermieter[/:]*in\b", "subtenant"),
    (r"\buntermieter\b", "subtenant"),
    (r"\buntermieterin\b", "subtenant"),
    (r"\bteilzeit[- ]untermieter[/:]*in\b", "part-time subtenant"),
    (r"\bteilzeit[- ]untermieter\b", "part-time subtenant"),
    (r"\bübernahme des vertrags\b", "lease takeover"),
    (r"\bvertragsübernahme\b", "lease takeover"),
    (r"\bmöbelübernahme\b", "furniture takeover"),
    (r"\bmit möbelübernahme\b", "with furniture takeover"),
    (r"\bübernahme\b", "takeover"),
    (r"\bbefristetes mietverhältnis bis\b", "temporary tenancy until"),
    (r"\bbefristetes mietverhältnis\b", "temporary tenancy"),
    (r"\bmietverhältnis\b", "tenancy"),
    (r"\bbefristet zu vermieten\b", "temporary for rent"),
    (r"\bbefristet zu mieten\b", "temporary to rent"),
    (r"\bzu vermieten\b", "for rent"),
    (r"\bzu vergeben\b", "available"),
    (r"\bzu mieten\b", "for rent"),
    (r"\bmieten ohne kaution\b", "deposit-free rent"),
    (r"\bohne kaution\b", "no deposit required"),
    (r"\b1 monat mietzinsfrei wohnen\b", "1 month rent-free living"),
    (r"\bmietzinsfrei wohnen\b", "rent-free living"),
    (r"\bmietzinsfrei\b", "rent-free"),
    (r"\bper sofort oder nach vereinbarung\b", "available immediately or by arrangement"),
    (r"\bab sofort oder nach vereinbarung\b", "available immediately or by arrangement"),
    (r"\bper sofort verfügbar\b", "available immediately"),
    (r"\bab sofort verfügbar\b", "available immediately"),
    (r"\bsofort verfügbar\b", "available immediately"),
    (r"\bsofort frei\b", "free immediately"),
    (r"\bper sofort\b", "available immediately"),
    (r"\bab sofort\b", "available immediately"),
    (r"\bab frühling\b", "from spring"),
    (r"\bab sommer\b", "from summer"),
    (r"\bab herbst\b", "from autumn"),
    (r"\bab winter\b", "from winter"),
    (r"\bnach vereinbarung\b", "by arrangement"),
    (r"\bper vereinbarung\b", "by arrangement"),
    (r"\bverlängerung möglich\b", "extension possible"),
    (r"\bvor sanierung\b", "before renovation"),
    (r"\berstbezug nach sanierung\b", "first occupancy after renovation"),
    (r"\berstbezug nach totalsanierung\b", "first occupancy after complete renovation"),
    (r"\berstvermietung nach sanierung\b", "first-time let after renovation"),
    (r"\berstvermietung nach totalsanierung\b", "first-time let after complete renovation"),
    (r"\berstbezug von\b", "first occupancy of"),
    (r"\berstbezug\b", "first occupancy"),
    (r"\berstvermietung\b", "first-time let"),
    (r"\bfrisch saniert(?:e[rs]?)?\b", "freshly renovated"),
    (r"\bfrischsaniert(?:e[rs]?)?\b", "freshly renovated"),
    (r"\bneu renoviert(?:e[rs]?)?\b", "newly renovated"),
    (r"\btotalsaniert(?:e[rs]?)?\b", "completely renovated"),
    (r"\bteilsaniert(?:e[rs]?)?\b", "partly renovated"),
    (r"\bsaniert(?:e[rsn]?)?\b", "renovated"),
    (r"\bbesichtigungstermin buchen\b", "book a viewing appointment"),
    (r"\bbesichtigungstermin\b", "viewing appointment"),
    (r"\bgartenliebhaber aufgepasst\b", "garden lovers take note"),
    (r"\bklein aber fein\b", "small but exquisite"),
    (r"\bletzte gelegenheit\b", "last opportunity"),
    (r"\bnur für studenten\b", "for students only"),
    (r"\bnur studenten\b", "students only"),
    (r"\bwochenaufenthalter\b", "weekly commuter"),
    (r"\bfür wochenaufenthalter\b", "for weekly commuter"),
    (r"\blieben sie's grosszügig\b", "love spacious living?"),
    (r"\btolles gesamtpaket\b", "great overall package"),
    (r"\bgesamtpaket\b", "overall package"),
    (r"\bjetzt entdecken\b", "discover now"),
    (r"\bjetzt profitieren\b", "benefit now"),
    (r"\bjetzt bewerben\b", "apply now"),
    # Location & Surroundings
    (r"\bam fuss vom gurten\b", "at the foot of the Gurten"),
    (r"\bam fuss des gurtens\b", "at the foot of the Gurten"),
    (r"\bam gurten\b", "at the Gurten"),
    (r"\bam aareufer\b", "on the Aare riverbank"),
    (r"\ban der aare\b", "by the Aare river"),
    (r"\bdirekt an der aare\b", "directly by the Aare river"),
    (r"\baarenähe\b", "near the Aare river"),
    (r"\baareblick\b", "Aare river view"),
    (r"\bam wohlensee\b", "by Lake Wohlen"),
    (r"\bauf den wohlensee\b", "overlooking Lake Wohlen"),
    (r"\bim herzen von bern\b", "in the heart of Bern"),
    (r"\bim herzen von\b", "in the heart of"),
    (r"\bmitten in bern\b", "in the centre of Bern"),
    (r"\bmitten in\b", "right in"),
    (r"\bim zentrum von\b", "in the centre of"),
    (r"\bim stadtzentrum\b", "in the city centre"),
    (r"\bim zentrum\b", "in the city centre"),
    (r"\bzentrumsnahe[rsn]?\b", "near city centre"),
    (r"\bin stadtnähe\b", "near the city"),
    (r"\bstadtnähe\b", "near the city"),
    (r"\bstadtnah\b", "close to the city"),
    (r"\bam stadtrand\b", "on the outskirts of the city"),
    (r"\bstadtrand\b", "outskirts of the city"),
    (r"\ban top[- ]lage\b", "in a prime location"),
    (r"\ban bester lage\b", "in a prime location"),
    (r"\ban ruhiger lage\b", "in a quiet location"),
    (r"\ban zentraler lage\b", "in a central location"),
    (r"\ban sonniger lage\b", "in a sunny location"),
    (r"\ban familienfreundlicher lage\b", "in a family-friendly location"),
    (r"\bin ruhiger lage\b", "in a quiet location"),
    (r"\bin zentraler lage\b", "in a central location"),
    (r"\bin der lorraine\b", "in Lorraine"),
    (r"\bin der länggasse\b", "in Länggasse"),
    (r"\bin der altstadt\b", "in the Old Town"),
    (r"\bnähe bahnhof\b", "near train station"),
    (r"\bnahe bahnhof\b", "near train station"),
    (r"\bbeim bahnhof\b", "at the train station"),
    (r"\bdirekt am bahnhof\b", "directly at train station"),
    (r"\bnähe uni(?:versität)?\b", "near university"),
    (r"\bnahe uni(?:versität)?\b", "near university"),
    (r"\buni[- ]nähe\b", "near university"),
    (r"\bnähe inselspital\b", "near Inselspital"),
    (r"\binsel[- ]nähe\b", "near Inselspital"),
    (r"\bnähe rosengarten\b", "near Rosengarten"),
    (r"\bgute öv[- ]anbindung\b", "good public transit connections"),
    (r"\bgute anbindung\b", "good connections"),
    (r"\bin gehdistanz\b", "within walking distance"),
    (r"\bim grünen\b", "surrounded by greenery"),
    (r"\bins grüne\b", "of greenery"),
    (r"\binselblick\b", "Inselspital view"),
    (r"\bgartenblick\b", "garden view"),
    (r"\balpenblick\b", "Alpine view"),
    (r"\balpensicht\b", "Alpine view"),
    (r"\brichtung alpen\b", "facing the Alps"),
    (r"\bweitsicht\b", "panoramic view"),
    (r"\bweitblick\b", "panoramic view"),
    (r"\bbergsicht\b", "mountain view"),
    (r"\bbergblick\b", "mountain view"),
    (r"\bseeblick\b", "lake view"),
    (r"\bstadtblick\b", "city view"),
    (r"\bausblick ins grüne\b", "view of greenery"),
    (r"\bsicht ins grüne\b", "view of greenery"),
    (r"\bausblick\b", "view"),
    # Features & Amenities
    (r"\bmit viel tageslicht\b", "with lots of natural light"),
    (r"\bmit tageslicht\b", "with natural light"),
    (r"\bmit sichtbalken\b", "with exposed wooden beams"),
    (r"\bmit kachelofen\b", "with tiled Swedish stove"),
    (r"\bmit viel umschwung\b", "with spacious surrounding grounds"),
    (r"\bmit umschwung\b", "with surrounding grounds"),
    (r"\bmit wintergarten\b", "with conservatory"),
    (r"\bmit eigenem bad\b", "with private bathroom"),
    (r"\bmit privatem bad\b", "with private bathroom"),
    (r"\beigenes bad\b", "private bathroom"),
    (r"\bgeteiltes bad\b", "shared bathroom"),
    (r"\bgemeinschaftsküche\b", "shared kitchen"),
    (r"\bmit grossem garten\b", "with large garden"),
    (r"\bmit garten\b", "with garden"),
    (r"\bmit gartensitzplatz\b", "with garden patio"),
    (r"\bgartensitzplatz\b", "garden patio"),
    (r"\bmit sitzplatz\b", "with patio"),
    (r"\bmit grosszügigem balkon\b", "with spacious balcony"),
    (r"\bmit grossem balkon\b", "with large balcony"),
    (r"\bmit 2 balkonen\b", "with 2 balconies"),
    (r"\bmit zwei balkonen\b", "with 2 balconies"),
    (r"\bmit zusätzlichem seitenbalkon\b", "with additional side balcony"),
    (r"\bmit balkon\b", "with balcony"),
    (r"\bmit terrasse\b", "with terrace"),
    (r"\bmit grosser terrasse\b", "with large terrace"),
    (r"\bmit dachterrasse\b", "with roof terrace"),
    (r"\bdachterrasse\b", "roof terrace"),
    (r"\bmit aussicht\b", "with view"),
    (r"\bmit weitsicht\b", "with panoramic view"),
    (r"\bmit bergsicht\b", "with mountain view"),
    (r"\bmit alpenblick\b", "with Alpine view"),
    (r"\bmit lift\b", "with elevator"),
    (r"\bohne lift\b", "without elevator"),
    (r"\bmit waschturm\b", "with private washing tower"),
    (r"\bmit parkplatz\b", "with parking space"),
    (r"\bmit einstellhallenplatz\b", "with indoor parking"),
    (r"\bmit hochwertigem ausbau\b", "with high-quality finish"),
    (r"\bhochwertiger ausbau\b", "high-quality finish"),
    (r"\balles inklusive\b", "all inclusive"),
    # Dialect and specific quarters
    (r"\bim breitsch\b", "in Breitenrain"),
    (r"\bbreitsch\b", "Breitenrain"),
    (r"\bfischermätterli\b", "Fischermätteli"),
    (r"\blorrainequartier\b", "Lorraine district"),
    (r"\bbreitenrainquartier\b", "Breitenrain district"),
    (r"\blänggassquartier\b", "Länggasse district"),
    (r"\blänggasse[- ]quartier\b", "Länggasse district"),
    (r"\bweissenbühlquartier\b", "Weissenbühl district"),
    (r"\bmattenhofquartier\b", "Mattenhof district"),
    (r"\bnesslerenquartier\b", "Nessleren district"),
    (r"\bplusenergie[- ]quartier\b", "plus-energy district"),
]

# Room & apartment type compound patterns (including standalone compound words)
ROOM_PATTERNS = [
    (r"\bzimmer in neubau[- ]duplex[- ]traumwohnung\b", "Room in new-build duplex dream apartment"),
    (r"\bzimmer in 3er[- ]wg\b", "Room in 3-person shared flat"),
    (r"\bzimmer in (\d+)er[- ]wg\b", r"Room in \1-person shared flat"),
    (r"\bzimmer in (\d+(?:\.5)?)[- ]zimmer[- ]wohnung\b", r"Room in \1-room apartment"),
    (r"\bzimmer in shared flat\b", "Room in shared flat"),
    (r"\bzimmer in wg\b", "Room in shared flat"),
    (r"\bzimmer in\b", "Room in"),
    (r"\bzimmer für wochenaufenthalter\b", "Room for weekly commuter"),
    (r"\bneubau[- ]duplex[- ]traumwohnung\b", "New-build duplex dream apartment"),
    (r"\bneubau[- ]wohnung\b", "New-build apartment"),
    (r"\baltstadt[- ]wohnung\b", "Old Town apartment"),
    (r"\baltstadtwohnung\b", "Old Town apartment"),
    (r"\baltbau[- ]dachwohnung\b", "Top-floor period apartment"),
    (r"\baltbaudachwohnung\b", "Top-floor period apartment"),
    (r"\baltbau[- ]wohnung\b", "Period apartment"),
    (r"\baltbauwohnung\b", "Period apartment"),
    (r"\baltbauwohung\b", "Period apartment"),
    (r"\bgarten[- ]wohnung\b", "Garden apartment"),
    (r"\bgartenwohnung\b", "Garden apartment"),
    (r"\bdach[- ]wohnung\b", "Top-floor apartment"),
    (r"\bdachwohnung\b", "Top-floor apartment"),
    (r"\bgalerie[- ]wohnung\b", "Gallery/loft apartment"),
    (r"\bgaleriewohnung\b", "Gallery/loft apartment"),
    (r"\battika[- ]wohnung\b", "Penthouse apartment"),
    (r"\battikawohnung\b", "Penthouse apartment"),
    (r"\battika[- ]residenz\b", "Penthouse residence"),
    (r"\battikaresidenz\b", "Penthouse residence"),
    (r"\bterrassen[- ]wohnung\b", "Terrace apartment"),
    (r"\bterrassenwohnung\b", "Terrace apartment"),
    (r"\bterrasenwohnung\b", "Terrace apartment"),
    (r"\bmaisonette[- ]wohnung\b", "Duplex apartment"),
    (r"\bmaisonettewohnung\b", "Duplex apartment"),
    (r"\bduplexwohnung\b", "Duplex apartment"),
    (r"\bmaisonette\b", "Duplex"),
    (r"\bloft[- ]wohnung\b", "Loft apartment"),
    (r"\bloftwohnung\b", "Loft apartment"),
    (r"\beinlieger[- ]wohnung\b", "Granny flat annex"),
    (r"\beinliegerwohnung\b", "Granny flat annex"),
    (r"\bjugendstil[- ]wohnung\b", "Art Nouveau apartment"),
    (r"\bjugendstilwohnung\b", "Art Nouveau apartment"),
    (r"\bstadt[- ]wohnung\b", "City apartment"),
    (r"\bstadtwohnung\b", "City apartment"),
    (r"\bfamilien[- ]wohnung\b", "Family apartment"),
    (r"\bfamilienwohnung\b", "Family apartment"),
    (r"\beinfamilienhaus\b", "Detached house"),
    (r"\bmehrfamilienhaus\b", "Apartment building"),
    (r"\breihenfamilienhaus\b", "Terraced house"),
    (r"\breihenhaus\b", "Terraced house"),
    (r"\bdoppelhaushälfte\b", "Semi-detached house"),
    (r"\bhochhaus\b", "High-rise"),
    (r"\bhochhuus\b", "High-rise"),
    (r"\btraum[- ]wohnung\b", "Dream apartment"),
    (r"\btraumwohnung\b", "Dream apartment"),
    (r"\bwohntraum\b", "Dream home"),
    (r"\bwohnglück\b", "Dream home"),
    (r"\bwohnoase\b", "Residential oasis"),
    (r"\bwohlfühloase\b", "Cosy oasis"),
    (r"\bstudierenden[- ]zimmer\b", "Student room"),
    (r"\bstudenten[- ]zimmer\b", "Student room"),
    (r"\bstudentenzimmer\b", "Student room"),
    (r"\bstudenten[- ]wohnung\b", "Student apartment"),
    (r"\bstudentenwohnung\b", "Student apartment"),
    (r"\bstudiowohnungen\b", "Studio apartments"),
    (r"\bstudiowohnung\b", "Studio apartment"),
    (r"\beinzel[- ]zimmer\b", "Single room"),
    (r"\beinzelzimmer\b", "Single room"),
    (r"\bdoppel[- ]zimmer\b", "Double room"),
    (r"\bdoppelzimmer\b", "Double room"),
    (r"\bmansarden[- ]zimmer\b", "Attic room"),
    (r"\bmansardenzimmer\b", "Attic room"),
    (r"\bmansarde\b", "Attic room"),
]

# Single-word dictionary for property terms
HOT_WORDS = {
    # Adjectives
    "helle": "Bright", "heller": "Bright", "helles": "Bright", "hellen": "Bright", "hell": "Bright",
    "lichtdurchflutete": "Light-flooded", "lichtdurchflutetes": "Light-flooded", "lichtdurchfluteter": "Light-flooded", "lichtdurchflutet": "Light-flooded",
    "sonnige": "Sunny", "sonniger": "Sunny", "sonniges": "Sunny", "sonnigen": "Sunny", "sonnig": "Sunny",
    "schöne": "Nice", "schöner": "Nice", "schönes": "Nice", "schönen": "Nice", "schönsten": "Most beautiful", "schön": "Nice",
    "wunderschöne": "Beautiful", "wunderschöner": "Beautiful", "wunderschönes": "Beautiful", "wunderschönen": "Beautiful",
    "traumhafte": "Fantastic", "traumhafter": "Fantastic", "traumhaftes": "Fantastic", "traumhaft": "Fantastic",
    "charmante": "Charming", "charmanter": "Charming", "charmantes": "Charming", "charmant": "Charming",
    "moderne": "Modern", "moderner": "Modern", "modernes": "Modern", "modernen": "Modern", "modern": "Modern",
    "topmoderne": "Ultra-modern", "topmoderner": "Ultra-modern", "topmodernes": "Ultra-modern", "topmodern": "Ultra-modern",
    "gemütliche": "Cosy", "gemütlicher": "Cosy", "gemütliches": "Cosy", "gemütlichen": "Cosy", "gemütlich": "Cosy",
    "heimelige": "Homely", "heimeliger": "Homely", "heimeliges": "Homely", "heimelig": "Homely",
    "ruhige": "Quiet", "ruhiger": "Quiet", "ruhiges": "Quiet", "ruhigen": "Quiet", "ruhigem": "Quiet", "ruhig": "Quiet",
    "zentrale": "Central", "zentraler": "Central", "zentrales": "Central", "zentralen": "Central", "zentral": "Central",
    "grosszügige": "Spacious", "grosszügiger": "Spacious", "grosszügiges": "Spacious", "grosszügigem": "Spacious", "grosszügigen": "Spacious", "grosszügig": "Spacious",
    "großzügige": "Spacious", "großzügiges": "Spacious",
    "geräumige": "Spacious", "geräumiger": "Spacious", "geräumiges": "Spacious", "geräumigen": "Spacious", "geräumig": "Spacious",
    "grosse": "Large", "grosser": "Large", "grosses": "Large", "grossem": "Large", "grossen": "Large", "gross": "Large",
    "große": "Large", "großer": "Large", "großes": "Large", "groß": "Large",
    "kleine": "Small", "kleiner": "Small", "kleines": "Small", "kleinem": "Small", "kleinen": "Small", "klein": "Small",
    "praktische": "Practical", "praktischer": "Practical", "praktisches": "Practical", "praktisch": "Practical",
    "zweckmässig": "Functional", "zweckmässige": "Functional",
    "möblierte": "Furnished", "möblierter": "Furnished", "möbliertes": "Furnished", "möbliert": "Furnished",
    "teilmöblierte": "Partly furnished", "teilmöblierter": "Partly furnished", "teilmöbliertes": "Partly furnished", "teilmöbliert": "Partly furnished",
    "unmöblierte": "Unfurnished", "unmöbliert": "Unfurnished",
    "befristete": "Temporary", "befristeter": "Temporary", "befristetes": "Temporary", "befristet": "Temporary",
    "unbefristete": "Permanent", "unbefristet": "Permanent",
    "temporäre": "Temporary", "temporäres": "Temporary", "temporär": "Temporary",
    "neue": "New", "neuer": "New", "neues": "New", "neuem": "New", "neuen": "New", "neu": "New",
    "neuwertige": "Like-new", "neuwertiger": "Like-new", "neuwertiges": "Like-new", "neuwertig": "Like-new",
    "renovierte": "Renovated", "renovierter": "Renovated", "renoviertes": "Renovated", "renovierten": "Renovated", "renoviert": "Renovated",
    "gepflegte": "Well-maintained", "gepflegter": "Well-maintained", "gepflegtes": "Well-maintained", "gepflegt": "Well-maintained",
    "luxuriöse": "Luxury", "luxuriöser": "Luxury", "luxuriöses": "Luxury", "luxus": "Luxury",
    "exklusive": "Exclusive", "exklusiver": "Exclusive", "exklusives": "Exclusive", "exklusiven": "Exclusive", "exklusiv": "Exclusive", "exlusive": "Exclusive",
    "einzigartige": "Unique", "einzigartiger": "Unique", "einzigartiges": "Unique", "einzigartig": "Unique",
    "attraktive": "Attractive", "attraktiver": "Attractive", "attraktives": "Attractive", "attraktiv": "Attractive", "attraktiven": "Attractive",
    "beliebte": "Popular", "beliebter": "Popular", "beliebtes": "Popular", "beliebt": "Popular", "beliebten": "Popular",
    "stilvolle": "Stylish", "stilvoller": "Stylish", "stilvolles": "Stylish", "stilvoll": "Stylish",
    "hochwertige": "High-quality", "hochwertiger": "High-quality", "hochwertiges": "High-quality", "hochwertigem": "High-quality", "hochwertig": "High-quality",
    "lebendige": "Lively", "lebendiges": "Lively", "lebendigen": "Lively",
    "günstige": "Affordable", "günstiges": "Affordable", "günstig": "Affordable",
    "preiswerte": "Affordable", "preiswertes": "Affordable", "preiswert": "Affordable",
    "faire": "Fair", "fairen": "Fair", "fair": "Fair",
    "perfekte": "Perfect", "perfekt": "Perfect",
    "ideale": "Ideal", "ideal": "Ideal",
    "tolle": "Great", "toller": "Great", "tolles": "Great", "toll": "Great",
    "privates": "Private", "private": "Private", "privatem": "Private", "privat": "Private",
    "zusätzliche": "Additional", "zusätzlicher": "Additional", "zusätzliches": "Additional", "zusätzlichem": "Additional",
    "naturnah": "Close to nature", "naturnahe": "Close to nature",
    "begehrte": "Coveted", "begehrter": "Coveted",
    "sonnenschein": "Sunshine",
    "sonne": "Sun",
    # Nouns
    "wohnung": "Apartment", "wohnungen": "Apartments",
    "zimmer": "Room",
    "studio": "Studio", "studios": "Studios",
    "haus": "House", "häuser": "Houses",
    "altbau": "Period building",
    "neubau": "New building",
    "altstadt": "Old Town",
    "dachgeschoss": "Attic floor",
    "balkon": "Balcony", "balkone": "Balconies", "balkonen": "Balconies",
    "terrasse": "Terrace",
    "garten": "Garden",
    "lift": "Elevator",
    "aussicht": "View", "sicht": "View",
    "lage": "Location",
    "park": "Park",
    "quartier": "District",
    "zentrum": "Centre",
    "stadt": "City",
    "nähe": "Near",
    "preis": "Price",
    "miete": "Rent",
    "mieten": "Rent",
    "vermietung": "Rent",
    "untermieter": "Subtenant",
    "monat": "Month", "monate": "Months",
    "familie": "Family",
    "gesucht": "Wanted",
    "frei": "Available",
    "verfügbar": "Available",
    "gallerie": "Gallery", "galerie": "Gallery",
    "erholungsgebiet": "Recreational area",
    "anbindung": "Connections",
    "stadtlage": "City location",
    "nord": "North", "süd": "South", "süden": "South", "ost": "East", "west": "West",
    "kaution": "Deposit",
    # Pronouns & Articles
    "ihr": "Your", "ihre": "Your", "ihrem": "Your", "ihren": "Your", "ihres": "Your",
    "sie": "You",
    "wir": "We",
    "ich": "I",
    "der": "the", "die": "the", "das": "the", "den": "the", "dem": "the", "des": "the",
    "ein": "a", "eine": "a", "einer": "a", "einem": "a", "einen": "a",
    # Prepositions & Connectors
    "mit": "with",
    "ohne": "without",
    "und": "and",
    "oder": "or",
    "bzw": "or",
    "für": "for",
    "im": "in",
    "in": "in",
    "an": "in",
    "am": "at",
    "ab": "from",
    "per": "from",
    "von": "from",
    "vom": "from the",
    "bis": "until",
    "zu": "to",
    "zum": "for",
    "zur": "for",
    "bei": "near",
    "beim": "at the",
    "vor": "before",
    "nach": "after",
    "über": "above",
    "auf": "on",
    "direkt": "directly",
    "jetzt": "now",
    "heute": "today",
    "sehr": "very",
    "links": "left",
    "rechts": "right",
    # Months in German
    "januar": "January", "jan": "Jan", "janfeb": "Jan-Feb",
    "februar": "February", "feb": "Feb",
    "märz": "March", "mar": "March",
    "april": "April", "apr": "Apr",
    "mai": "May",
    "juni": "June", "jun": "Jun",
    "juli": "July", "jul": "Jul",
    "august": "August", "aug": "Aug",
    "september": "September", "sep": "Sep", "sept": "Sep",
    "oktober": "October", "okt": "Oct",
    "november": "November", "nov": "Nov",
    "dezember": "December", "dez": "Dec",
}

# French real estate terms commonly seen in Bern listings
FRENCH_PATTERNS = [
    (r"\bbel appartement lumineux\b", "Beautiful bright apartment"),
    (r"\bappartement lumineux\b", "Bright apartment"),
    (r"\bappartement meublé\b", "Furnished apartment"),
    (r"\bchambre en colocation\b", "Room in shared flat"),
    (r"\bchambre meublée\b", "Furnished room"),
    (r"\bchambre\b", "Room"),
    (r"\bcolocation\b", "Shared flat"),
    (r"\bdisponible immédiatement\b", "available immediately"),
    (r"\bdisponible de suite\b", "available immediately"),
    (r"\bà convenir\b", "by arrangement"),
    (r"\bavec balcon\b", "with balcony"),
    (r"\bavec terrasse\b", "with terrace"),
    (r"\bavec jardin\b", "with garden"),
    (r"\bcharges comprises\b", "utilities included"),
    (r"\bproche de la gare\b", "near train station"),
    (r"\bproche (?:de )?l'université\b", "near university"),
    (r"(\d+(?:[.,]\d+)?)\s*pièces?\b", r"\1-room apartment"),
    (r"\bappartement\b", "Apartment"),
    (r"\bà berne\b", "in Bern"),
]

# Proper Bern places, landmarks & projects that must be preserved
BERN_PRESERVED = {
    "bern", "breitenrain", "breitsch", "länggasse", "mattenhof", "kirchenfeld",
    "lorraine", "bümpliz", "bethlehem", "weissenbühl", "monbijou", "sandrain",
    "marzili", "schosshalde", "wankdorf", "bolligen", "ostermundigen", "köniz",
    "muri", "ittigen", "zollikofen", "wabern", "bremgarten", "kehrsatz", "fischermätteli",
    "fischermätterli", "rossfeld", "gurten", "aare", "rosengarten", "eichholz",
    "worblaufen", "hinterkappelen", "gümligen", "loryplatz", "ostring", "studentlodge",
    "altstadt", "inselspital", "insel", "urban square", "liebefeld", "niederwangen",
    "schliern", "eigerplatz", "spiegel", "wankdorfcity", "tscharnergut", "bäretower",
    "brünnen", "stöckacker", "steinhölzli", "obstberg", "elfenau", "murifeld", "holligen",
    "ausserholligen", "wittigkofen", "sulgenau", "matte", "thoracker", "altenberg",
    "wohlensee", "tinguelyweg", "mitteldorfstrasse", "kappelenring", "feuerfalter",
}


GERMAN_INDICATORS = re.compile(
    r"\b(zimmer|wohnung|wohnungen|wg|whg|altbau|neubau|dachwohnung|möbliert|nachmieter|"
    r"untermiete|befristet|sofort|per sofort|ab sofort|ruhige|helle|schöne|grosszügige|"
    r"zentrale|mit|und|für|im|am|an der|in der|nähe|sanierte|erstbezug|zu vermieten|"
    r"einfamilienhaus|grosszügig|gemütlich|stadtnähe|gesucht|balkon|garten)\b|[äöüÄÖÜß]",
    re.IGNORECASE,
)
ENGLISH_INDICATORS = re.compile(
    r"\b(apartment|flat|room|bedroom|studio|bright|quiet|furnished|available|near|shared flat|"
    r"sublet|spacious|student|cosy|temporary|historic|looking for|flatmate|long-term)\b",
    re.IGNORECASE,
)


def is_already_english(title: str) -> bool:
    """True if the title is already predominantly in English and contains no German indicators."""
    if not title:
        return True
    return bool(ENGLISH_INDICATORS.search(title)) and not bool(GERMAN_INDICATORS.search(title))


# --- French titles -------------------------------------------------------------------------
# Listings from the French-speaking part of Switzerland (and a few in Bern) have French titles.
# The German steps in translate_property_title work word by word, which doesn't fit French
# (adjectives follow the noun, articles and prepositions differ) and used to give mixed titles
# such as "Apparemment 1-room apartment et demi". French titles therefore get their own phrase
# rules, and are only returned translated if every word was understood. Otherwise the original
# title is returned unchanged: an untranslated title is honest, a half-translated one misleads.

# Words that mark a title as French (a German indicator overrides them).
FRENCH_INDICATORS = re.compile(
    r"\b(appartements?|appart|chambres?|pièces?|logements?|maison|colocation|collocation|coloc|louer|loue|"
    r"sous-loue|cherche|recherche|meublée?s?|lumineux|lumineuse|spacieux|spacieuse|immédiatement|disponible|"
    r"proche|attique|rez-de-chaussée|étage|cuisine|jardin|balcon|ensoleillée?|magnifique|"
    r"et demie?|à louer|centre-ville|calmes?|indépendante?s?|rénovée?s?|jolie?|vieille|"
    r"étudiante?s?|libre|dès|lac|vue)\b",
    re.IGNORECASE,
)
# Small words that only French titles have. If the French rules can't translate a title that has
# one, it is returned unchanged; without one, it may be German after all ("Charmante 2-Zimmerwohnung")
# and goes through the German steps as before.
FRENCH_FUNCTION_WORDS = re.compile(r"\b(?:à|et|du|pour|avec|une|dans|chez|sur)\b|[éèêàçù]", re.IGNORECASE)

_N = r"(\d+(?:\.5)?)"  # a room count after FRACTIONS ("3,5" and "3 ½" are already "3.5")
_ROOMS = r"(?:pièces?|pces?|p\.)"
_HOME = r"(?:appartement|appart\.?)"
_OF = r"(?:de\s+la\s+|de\s+l['’]|du\s+|des\s+|de\s+|d['’])"

# Applied in this order, case-insensitively, to the whole title.
FRENCH_RULES = [
    # Room counts written out: "1 pièce et demie", "une pièce et demi", "trois pièces".
    (rf"\b(\d+)\s*{_ROOMS}\s+et\s+demie?\b", r"\1.5 pièces"),
    (r"\b(\d+)\s+et\s+demie?\s+pièces?\b", r"\1.5 pièces"),
    (r"\bune?\s+pièces?\s+et\s+demie?\b", "1.5 pièces"),
    (r"\bune\s+pièce\b", "1 pièce"),
    (r"\bdeux\s+pièces\b", "2 pièces"), (r"\btrois\s+pièces\b", "3 pièces"),
    (r"\bquatre\s+pièces\b", "4 pièces"), (r"\bcinq\s+pièces\b", "5 pièces"),
    # Someone looking for a home (these ads exist on Flatfox too).
    (r"\b(?:je\s+)?(?:re)?cherche\s+(?:une\s+)?(?:colocation|collocation|coloc)\b", "looking for a flatshare"),
    (r"\b(?:je\s+)?(?:re)?cherche\s+une?\s+", "looking for a "),
    (r"\b(?:je\s+)?(?:re)?cherche\s+", "looking for "),
    (r"\b1er\b(?!\s+étage)", "1"),  # "dès le 1er janvier"
    # A room is one room: "chambre individuelle 1 pièce" is a single room, not a 1-room flat.
    (rf"\b(chambres?(?:\s+individuelles?|\s+doubles?|\s+meublées?)?)\s+(?:de\s+)?1\s*{_ROOMS}", r"\1"),
    # Homes with a room count.
    (rf"\b{_HOME}((?:\s+[a-zéèêàâîôûç]+){{0,2}}?)\s+de\s+{_N}\s*{_ROOMS}", r"\2-room apartment\1"),
    (rf"\b{_HOME}\s+{_N}\s*{_ROOMS}", r"\1-room apartment"),
    (rf"\b{_N}\s*{_ROOMS}\s+{_HOME}\b", r"\1-room apartment"),
    (rf"\b{_N}\s+{_HOME}\b", r"\1-room apartment"),
    (rf"\blogements?\s+(?:de\s+)?{_N}\s*{_ROOMS}", r"\1-room apartment"),
    (rf"\bstudio\s+(?:de\s+)?{_N}\s*{_ROOMS}", r"\1-room studio"),
    (rf"\bmaison\s+individuelle\s+(?:de\s+)?{_N}\s*{_ROOMS}", r"\1-room detached house"),
    (rf"\bmaison\s+(?:de\s+)?{_N}\s*{_ROOMS}", r"\1-room house"),
    (rf"\bduplex\s+(?:de\s+)?{_N}\s*{_ROOMS}", r"\1-room duplex"),
    (rf"\battique\s+(?:de\s+)?{_N}\s*{_ROOMS}", r"\1-room penthouse"),
    (rf"\bvilla\s+(?:de\s+)?{_N}\s*{_ROOMS}", r"\1-room villa"),
    (rf"\b{_N}\s*{_ROOMS}", r"\1-room apartment"),
    # Rooms and shared flats.
    (r"\bchambres?\s+(?:dans\s+(?:une\s+)?|en\s+)(?:colocation|collocation|coloc)\b", "room in a shared flat"),
    (r"\bchambres?\s+individuelles?\b", "single room"),
    (r"\bchambres?\s+doubles?\b", "double room"),
    (r"\bchambres?\s+(?:d['’]|pour\s+)étudiante?s?\b", "student room"),
    (r"\bchambres\b", "rooms"), (r"\bchambre\b", "room"),
    (r"\b(?:colocation|collocation|coloc)\b", "shared flat"),
    (r"\bcolocataires?\b", "flatmate"),
    # Other kinds of home.
    (r"\bmaison\s+individuelle\b", "detached house"), (r"\bmaison\b", "house"),
    (r"\bappartements\b", "apartments"), (rf"\b{_HOME}", "apartment"),
    (r"\blogements?\b", "home"), (r"\battique\b", "penthouse"),
    # Renting.
    (r"\b(?:à\s+)?sous-louer\b|\ben\s+sous-location\b|\bsous-location\b|\b(?:je\s+)?sous-loue\b", "sublet"),
    (r"\bà\s+louer\b", "for rent"), (r"\b(?:je\s+)?loue\b", "for rent"),
    (r"\bà\s+l['’]année\b|\blongue\s+durée\b", "long-term"), (r"\bcourte\s+durée\b", "short-term"),
    (r"\btemporaire\b", "temporary"),
    # Furnishing and qualities. The order of nouns and adjectives is fixed further down.
    (r"\b(?:partiellement|en\s+partie|semi-)\s*meublée?s?\b", "partly furnished"),
    (r"\bnon[\s-]+meublée?s?\b", "unfurnished"), (r"\bmeublée?s?\b", "furnished"),
    (r"\blumineu(?:x|se|ses)\b", "bright"), (r"\bspacieu(?:x|se|ses)\b", "spacious"),
    (r"\bau\s+calme\b", "in a quiet area"), (r"\bensoleillée?s?\b", "sunny"), (r"\bcalmes?\b", "quiet"), (r"\brénovée?s?\b", "renovated"),
    (r"\bneu(?:f|ve|ves)\b", "new"), (r"\bmodernes?\b", "modern"), (r"\bcharmante?s?\b", "charming"),
    (r"\bmagnifiques?\b", "beautiful"), (r"\bsuperbes?\b", "superb"), (r"\bjolie?s?\b", "nice"),
    (r"\bbel(?:le)?s?\b|\bbeaux?\b", "beautiful"), (r"\bgrande?s?\b", "large"), (r"\bpetite?s?\b", "small"),
    (r"\bagréables?\b", "pleasant"), (r"\bconfortables?\b", "comfortable"), (r"\bidéale?s?\b", "ideal"),
    (r"\bpratiques?\b", "practical"), (r"\bindépendante?s?\b", "self-contained"), (r"\bcosy\b", "cosy"),
    (r"\bde\s+(?:haut\s+)?standing\b", "high-end"),
    # Rooms, fittings and outdoor space.
    (r"\bcuisine\s+(?:agencée|équipée)\b", "fitted kitchen"), (r"\bcuisine\b", "kitchen"),
    (r"\bsalles?\s+de\s+bains?\b|\bsdb\b", "bathroom"), (r"\bdouche\b", "shower"),
    (r"\bbalcons?\b", "balcony"), (r"\bterrasses?\b", "terrace"), (r"\bjardins?\b", "garden"),
    (r"\bvue\s+(?:sur\s+(?:le\s+)?)?lac\b", "lake view"), (r"\bvue\s+(?:sur\s+(?:les\s+)?)?(?:alpes|montagnes)\b", "mountain view"),
    (r"\bvue\b", "view"), (r"\bcave\b", "cellar"), (r"\bascenseur\b", "lift"),
    (r"\bplaces?\s+de\s+parc\b|\bparking\b", "parking"), (r"\bgarage\b", "garage"),
    (r"\brez-de-chaussée\b", "ground floor"),
    (r"\b1(?:er|re)\s+étage\b", "1st floor"), (r"\b2(?:e|ème)\s+étage\b", "2nd floor"),
    (r"\b3(?:e|ème)\s+étage\b", "3rd floor"), (r"\b(\d+)(?:e|ème)\s+étage\b", r"\1th floor"), (r"\bétage\b", "floor"),
    # Where and when.
    (r"\bà\s+(\d+)\s*min(?:utes?)?\s+(?:de\s+la\s+|de\s+l['’]|du\s+|des\s+)", r"\1 min from the "),
    (rf"\bà\s+(\d+)\s*min(?:utes?)?\s+{_OF}?", r"\1 min from "),
    (rf"\b(?:proche|près)\s+{_OF}?gare\b", "near the station"), (rf"\b(?:proche|près)\s+{_OF}?(?:université|uni|epfl|unil)\b", "near the university"),
    (rf"\b(?:proche|près)\s+{_OF}?", "near "),
    (r"\bcentre[\s-]+ville\b", "town centre"), (r"\bau\s+centre\b", "in the centre"), (r"\bcentre\b", "centre"),
    (r"\b(?:en|dans\s+la)\s+vie(?:i)?lle[\s-]+ville\b", "in the old town"), (r"\bvie(?:i)?lle[\s-]+ville\b", "old town"),
    (r"\bgare\b", "station"), (r"\buniversité\b", "university"), (r"\bquartier\b", "district"), (r"\bville\b", "town"),
    (r"\bberne\b", "Bern"), (r"\bgenève\b", "Geneva"),
    (r"\bdisponible\s+(?:immédiatement|de\s+suite|tout\s+de\s+suite)\b|\b(?:de\s+suite|tout\s+de\s+suite|immédiatement)\b", "available immediately"),
    (r"\bdisponible\s+dès\s+(?:le\s+)?\b", "available from "), (r"\bdès\s+(?:le\s+)?\b", "from "),
    (r"\bdisponibles?\b|\blibres?\b", "available"), (r"\bà\s+convenir\b", "by arrangement"),
    (r"\bcharges\s+(?:comprises|incluses)\b|\bcc\b", "incl. utilities"), (r"\bpar\s+mois\b", "per month"),
    (r"\bpour\s+étudiante?s?\b", "for students"), (r"\bétudiante?s?\b", "students"),
    (r"\bjanvier\b", "January"), (r"\bfévrier\b", "February"), (r"\bmars\b", "March"), (r"\bavril\b", "April"),
    (r"\bmai\b", "May"), (r"\bjuin\b", "June"), (r"\bjuillet\b", "July"), (r"\baoût\b", "August"),
    (r"\bseptembre\b", "September"), (r"\boctobre\b", "October"), (r"\bnovembre\b", "November"), (r"\bdécembre\b", "December"),
    # Small words, last.
    (r"\bet\b", "and"), (r"\bavec\b", "with"), (r"\bsans\b", "without"), (r"\bpour\b", "for"),
    (r"\bdans\b|\ben\b", "in"), (r"\bsur\b", "on"), (r"\btrès\b", "very"),
    (r"\bau(?:x)?\b", "in the"), (r"(?:\s|^)à(?=\s)", " in"),
    (rf"(?:\s|^){_OF}", " of "), (r"\b(?:les?|la)\s+|\bl['’]", ""), (r"\bune?\b", "a"),
]

# French adjectives follow the noun ("appartement lumineux"); English puts them first.
_ADJECTIVES = (r"(?:partly furnished|unfurnished|furnished|bright|spacious|sunny|quiet|renovated|new|modern|charming|"
               r"beautiful|superb|nice|large|small|pleasant|comfortable|ideal|practical|self-contained|cosy|high-end)")
_NOUNS = r"(?:(?:\d+(?:\.5)?-room\s+)?(?:apartments?|rooms?|studio|house|home|penthouse|duplex|villa|loft|shared flat))"
_REORDER = re.compile(rf"\b({_NOUNS})((?:,?\s+(?:and\s+)?{_ADJECTIVES})+)\b", re.IGNORECASE)

# Every word of a translated French title must be one of these (or a place name), otherwise the
# title wasn't fully understood and is returned unchanged.
_FRENCH_OUTPUT_WORDS = {
    word.lower()
    for _, replacement in FRENCH_RULES
    for word in re.findall(r"[^\W\d_]+", replacement)
    if word.lower() not in ("pièce", "pièces")  # an intermediate step, not English
} | {"apartment", "room", "rooms", "studio", "house", "villa", "duplex", "loft", "penthouse", "min", "chf", "fr", "m", "max",
     "flatshare", "a", "an", "the", "of", "near", "from", "per", "month", "incl", "utilities", "to"}


def _translate_french(title: str) -> str | None:
    """The English title, or None if part of it wasn't understood."""
    text = title
    for pattern, repl in FRACTIONS:
        text = re.sub(pattern, repl, text, flags=re.IGNORECASE)
    for pattern, repl in FRENCH_RULES:
        text = re.sub(pattern, repl, text, flags=re.IGNORECASE)
    text = re.sub(r"\s+", " ", text).strip()

    def reorder(match: re.Match) -> str:
        adjectives = re.sub(r",?\s+and\s+|,\s*", " ", match.group(2)).strip()
        return f"{adjectives} {match.group(1).lower()}"

    text = _REORDER.sub(reorder, text)
    text = re.sub(r"\ba (?=[aeiou])", "an ", text)
    text = re.sub(r"\s+([,.:;!?])", r"\1", text)
    text = re.sub(r"^[/\\|,;:–— -]+|[,;:–— -]+$", "", text).strip()

    words = list(re.finditer(r"[^\W\d_]+", text))
    for index, match in enumerate(words):
        word = match.group(0)
        if word.lower() in _FRENCH_OUTPUT_WORDS or word.lower() in BERN_PRESERVED:
            continue
        # A capitalised word is a place or a name ("St-Sulpice NE", "Lausanne"), except the first
        # word, which is capitalised anyway, unless punctuation follows it ("Lausanne: …").
        followed_by_punctuation = re.match(r"\s*[,:–—-]", text[match.end():]) is not None
        if word[0].isupper() and (index > 0 or followed_by_punctuation):
            continue
        return None
    return text[0].upper() + text[1:] if text else None


def translate_property_title(title: str) -> str:
    """Translates a Swiss property listing title to natural English with high accuracy."""
    if not title or not title.strip():
        return ""
    text = title.strip()
    if FRENCH_INDICATORS.search(text) and not GERMAN_INDICATORS.search(text):
        # French: translated completely, or not at all (see FRENCH_RULES).
        french = _translate_french(text)
        if french:
            return french
        if FRENCH_FUNCTION_WORDS.search(text):
            return text
    if is_already_english(text):
        return text

    # Step 1: Normalize fractions like "2 1/2" -> "2.5"
    for pattern, repl in FRACTIONS:
        text = re.sub(pattern, repl, text, flags=re.IGNORECASE)

    # Step 2: Normalize real estate abbreviations (e.g. "3.5-ZW" -> "3.5-room apartment")
    for pattern, repl in ABBREVIATIONS:
        text = re.sub(pattern, repl, text, flags=re.IGNORECASE)

    # Step 3: French multi-word patterns
    for pattern, repl in FRENCH_PATTERNS:
        text = re.sub(pattern, repl, text, flags=re.IGNORECASE)

    # Step 4: Swiss German hot phrases (longest matches first)
    for pattern, repl in HOT_PHRASES:
        text = re.sub(pattern, repl, text, flags=re.IGNORECASE)

    # Step 5: Room and apartment compound types
    for pattern, repl in ROOM_PATTERNS:
        text = re.sub(pattern, repl, text, flags=re.IGNORECASE)

    # Step 6: Word-by-word dictionary translation
    def replace_token(match):
        token = match.group(0)
        low = token.lower()
        if low in BERN_PRESERVED:
            if low == "studentlodge":
                return "studentlodge"
            if low == "wankdorfcity":
                return "WankdorfCity"
            if low == "bäretower":
                return "BäreTower"
            return low.capitalize()
        if low in HOT_WORDS:
            val = HOT_WORDS[low]
            if match.start() == 0:
                return val.capitalize()
            return val.lower()
        return token

    text = re.sub(r"\b[a-zA-ZäöüÄÖÜßéèàâêîôûç]+\b", replace_token, text)

    # Step 7: Clean formatting artifacts
    # Fix room counts and compounds: "3.5 room" -> "3.5-room"
    text = re.sub(r"(\d+(?:\.5)?)\s+(room|person)\b", r"\1-\2", text, flags=re.IGNORECASE)
    # Fix awkward hyphens like "3.5-room-top-floor apartment" -> "3.5-room top-floor apartment"
    text = re.sub(r"(\d+(?:\.5)?-room)-([A-Za-z])", r"\1 \2", text)
    # Fix trailing hyphen before words like "3.5-room-apartment" -> "3.5-room apartment"
    text = re.sub(r"(\d+(?:\.5)?-room)-(apartment|house)\b", r"\1 \2", text, flags=re.IGNORECASE)
    # Clean redundant spaces and punctuation
    text = re.sub(r"\s+", " ", text).strip()
    text = re.sub(r"\s+([,.:;!?])", r"\1", text)
    # Remove leading decorative symbols like "// " or "- "
    text = re.sub(r"^[/\\| -]+", "", text).strip()
    if text:
        text = text[0].upper() + text[1:]
    return text


def export_glossary_json(dest_path: Path) -> None:
    """Exports the hot property words and phrases into a structured, human-readable JSON file."""
    glossary = {
        "title": "Swiss Real Estate Property Glossary (German to English)",
        "description": "Curated hot words, compound terms, abbreviations, and marketing phrases in Swiss property listings.",
        "abbreviations": {
            "ZW": "Zimmerwohnung -> Room apartment",
            "Whg": "Wohnung -> Apartment",
            "Zi": "Zimmer -> Room",
            "WG": "Wohngemeinschaft -> Shared flat",
            "OG": "Obergeschoss -> Floor / Upper floor",
            "EG": "Erdgeschoss -> Ground floor",
            "HP": "Hochparterre -> Raised ground floor",
            "UG": "Untergeschoss -> Basement",
            "EFH": "Einfamilienhaus -> Detached house",
            "MFH": "Mehrfamilienhaus -> Apartment building",
            "NK": "Nebenkosten -> Utility charges",
            "inkl. NK": "Inklusive Nebenkosten -> Incl. utilities",
            "exkl. NK": "Exklusive Nebenkosten -> Excl. utilities",
        },
        "hot_property_words": {k: v for k, v in HOT_WORDS.items() if len(k) > 2},
        "compound_apartment_types": {
            "Altbauwohnung": "Period apartment (pre-war building with high ceilings)",
            "Neubauwohnung": "New-build modern apartment",
            "Dachwohnung": "Top-floor / attic apartment",
            "Gartenwohnung": "Garden apartment with direct ground access",
            "Attikawohnung": "Penthouse apartment (top terrace level)",
            "Maisonettewohnung": "Duplex apartment over two floors",
            "Loftwohnung": "Loft open-plan apartment",
            "Altstadtwohnung": "Old Town historic apartment",
            "Einfamilienhaus": "Single-family detached house",
            "Mädels-WG": "All-female shared flat",
            "Studenten-WG": "Student shared flat",
            "Mansardenzimmer": "Attic single room",
            "Wohntraum": "Dream home",
            "Wohlfühloase": "Cosy residential oasis",
        },
        "marketing_and_tenancy_phrases": {
            "Nachmieter gesucht": "Replacement tenant wanted",
            "Mitbewohner gesucht": "Flatmate wanted",
            "Per sofort / ab sofort": "Available immediately",
            "Nach Vereinbarung": "By arrangement",
            "Befristetes Mietverhältnis": "Temporary tenancy",
            "Zur Untermiete": "For sublet",
            "Mieten ohne Kaution": "Deposit-free rent",
            "Erstbezug nach Sanierung": "First occupancy after renovation",
            "Erstvermietung": "First-time let",
            "Besichtigungstermin buchen": "Book a viewing appointment",
            "Hier könnte Ihr Wohntraum in Erfüllung gehen": "Your dream home could come true here",
            "Wohnen an ruhiger Lage": "Living in a quiet location",
            "Wohnen im Grünen": "Living surrounded by greenery",
            "Wohnen an der Aare": "Living by the Aare river",
        },
        "amenities_and_features": {
            "mit Gartensitzplatz": "with garden patio",
            "mit Dachterrasse": "with roof terrace",
            "mit Balkon": "with balcony",
            "mit Wintergarten": "with conservatory",
            "mit Aussicht / Weitsicht": "with panoramic view",
            "mit Lift": "with elevator",
            "mit Waschturm": "with private washing tower",
            "mit Kachelofen": "with tiled Swedish stove",
            "lichtdurchflutet": "light-flooded with natural light",
        },
        "bern_locations_preserved": sorted(list(BERN_PRESERVED)),
    }
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    with open(dest_path, "w", encoding="utf-8") as f:
        json.dump(glossary, f, indent=2, ensure_ascii=False)
