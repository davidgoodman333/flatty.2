# Flatty final presentation: speaker notes

Ten slides. The slides only give the structure; we talk. Each slide names its speaker in the bottom-left corner.

- Mahircan: slides 1 and 2
- David: slides 3, 4 and 5
- Bozhidar: slides 6 and 7
- Karlis: slides 8, 9 and 10

All numbers come from the paper ([../paper/flatty-paper.pdf](../paper/flatty-paper.pdf)).

## 1. Helping international students find a flat in Bern (Mahircan)

Who we are: four international students at BFH who searched for a flat in Bern ourselves. Flatty helps international students decide which flats to apply for, and apply.

## 2. Switzerland has a housing shortage (Mahircan)

Only 0.44 % of flats in the city of Bern were vacant on 1 June 2025 (351 flats), against about 1 % for Switzerland. We interviewed nine international students. All nine searched from abroad, for one semester or one year. The three who searched the open market sent about 30, about 80 and over 100 applications and mostly heard nothing. This is why we did the project.

## 3. What students told us (David)

Five of the eight students who ranked the cards put fake listings and scams first. Four named high rents as the hardest part. Students also did not know which listings were worth applying to or why landlords did not reply; four needed help writing in German; listings are spread over many sites. All nine would still apply if a tool said a reply was unlikely.

## 4. Flatty (David)

One list of listings from sources that allow it, with a budget filter and price sort. Each listing shows a reply chance with its reasons and a scam risk. Titles and descriptions are translated into English.

## 5. The application e-mail (David)

The language model writes only the personal introduction. The facts landlords ask for, such as non-smoker, no pets or coming to the viewing, are ready-made sentences the student adds with one click, so the model cannot invent them. The e-mail is in the listing's language, with an English version to read. A browser extension brings Flatty's checks to listings on other sites.

## 6. Will the landlord reply? (Bozhidar)

A reply chance for each listing from 16 facts about the student and the listing, with fixed weights. The language model reads the landlord's wishes from the description, such as not looking for students. From 50 % the listing counts as likely, and the page shows the top reasons for and against. Since students apply anyway, Flatty sorts by it and never hides a listing.

## 7. Is it a scam? (Bozhidar)

A scam risk for each listing from fixed rules. Red flags from Swiss police and consumer warnings weigh most: money before a viewing, no viewing, a risky payment channel. Other signs: no street address, rent far below similar flats, copied text, missing photos. The page shows what raises and lowers the risk. It only warns; the student decides.

## 8. A landlord compared our first e-mails (Karlis)

A private landlord compared 10 blind pairs: Flatty version 1 against a general AI chatbot. The landlord chose the chatbot in all 10, for its information, not its tone. Flatty's e-mails were honest but too short (about 50 words). Every chatbot e-mail invented facts about the applicant, such as a long stay or no pets. The landlord's comments told us what a good first e-mail needs.

## 9. Iterations and user tests (Karlis)

Version 2 was built from the landlord's feedback: the model writes only the paragraph about the student, and the facts come from fixed sentences. Five students tested Flatty, the first three with version 1 of the e-mail and the last two with version 2. Four answered the questionnaire: useful 4.6 of 5, easy to use 4.5 of 5, and a System Usability Scale score of 85, where 68 is average. No tester found anything made up in the e-mail. Version 3, the final one on slide 5, came after the tests.

## 10. A good MVP, not yet complete (Karlis)

Next: test the final e-mail with agencies, property managers and more private landlords, and with more types of students. Sort out the legal questions: agreements with listing platforms and a full privacy notice. The housing shortage is not going away, and international students struggle most with it and want a solution.
