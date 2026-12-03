# Flatty final presentation: speaker notes

About 15 minutes in total. The timings are suggestions.

## 1. Where generative AI helps international students find a flat in Bern

About 20 seconds. Introduce the team and the one-line idea: Flatty helps international students in Bern decide which flats to apply for, and apply. Say that we walk through all six steps of the human-centred prompting cycle and end with the final solution. Suggested split for four speakers (adjust as you like): [Speaker 1] slides 1 to 5, problem and step 1; [Speaker 2] slides 6 to 11, research question, prompt and expert review; [Speaker 3] slides 12 to 15, iteration and user test; [Speaker 4] slides 16 to 22, final solution and conclusion.

## 2. Bern has almost no free flats, and students search from abroad.

About 45 seconds. International students come to Bern for a semester or a year and have to find a home, usually while they are still abroad. The market they enter is one of the tightest in Switzerland: on 1 June 2025 only 0.44 percent of flats in the city were vacant, 351 flats, against about 1 percent nationally. Listings are spread over several platforms and written in German or French. Without a Swiss permit, phone number, bank account or guarantor, students may be at a disadvantage. And the shortage attracts scams: reports of fake rental listings nearly doubled within two years, and the typical scam asks for money before any viewing.

## 3. We followed the six steps of the human-centred prompting cycle.

About 45 seconds. We followed the human-centred prompting cycle from the course, LU3. Step 1, problem understanding: nine student interviews. Step 2, solution understanding: a private landlord compared e-mails in blind pairs and told us what a good first e-mail needs. Step 3, prompt engineering: our zero-shot prompt on a local model, qwen3:8b, after trying seven prompts in over a thousand test runs. Step 4, evaluation: the expert's choice plus a check of the facts, and a user test with five students. Step 5: two more versions of the e-mail and 14 changes to the app. Step 6: the prototype online and a Chrome extension. The application e-mail is our main thread: it went through all six steps.

## 4. Nine students, one situation: searching from abroad.

About 50 seconds. We interviewed nine international students who had searched for a flat in Bern, before showing them anything of Flatty. All nine searched from abroad, for one semester or one year; none is fluent in German; and none had a Swiss phone number or a guarantor in Switzerland while searching. Five found a place through a housing provider; four went to the open market. The three who searched the open market for months applied widely and mostly heard nothing: about 80 applications for 3 to 4 replies, over 100 with 15 to 20 percent answered, about 30 for about 10. In the words of one student: "So it was just grinding your teeth and going through it."

## 5. Scams come first, price second.

About 45 seconds. At the end of each interview we showed five cards with the pain points we had assumed in our pitch. Fake listings and deposit scams came first for six of the nine students. Price came up before the cards: four named high rents as the hardest part. Each pain point maps to a feature in Flatty, shown in the right column. One important finding for the design: all nine said they would still apply even if a tool said a reply was unlikely. So the reply likelihood is used to sort listings, not to hide them.

## 6. Where and how can generative AI help international students in Bern find a flat, from judging listings to applying for them, in a way they understand and trust?

About 30 seconds. Read the research question slowly. Then the user story that sums up the interviews: a student searching from abroad wants to know which listings are genuine and likely to answer, and to send each landlord a good application, so that they have a place to live when they arrive. The question has two parts we answer: where generative AI helps, and how it should be combined with other parts of the tool so that students understand and trust it.

## 7. Four hypotheses, tested with an expert and with users.

About 40 seconds. Four hypotheses. H1: a prompt with rules for structure, length and the use of facts writes a better application than a general chatbot given a simple request, because instructions shape output and invented facts are a known weakness. H2: explanations help users calibrate trust, so showing the facts behind the estimate should raise trust. H3: following the technology acceptance model, students should find Flatty useful and easy to use. H4 checks an assumption of our reply model: that landlords reply less to applicants who don't speak the listing's language. H1 and H4 are tested with the expert, H2 and H3 in the user test.

## 8. A zero-shot prompt with strict rules, on a local model.

About 35 seconds. Step 3: prompt engineering. Version 1 of the e-mail prompt is zero-shot: one system prompt with rules and one user message with the listing's main facts and the student's facts, no examples. The rules: write in the first person, use every fact once, add nothing, never invent documents, income, names or dates, keep a fixed greeting and viewing request, and at most 130 words. It runs on qwen3:8b, a small model on our own computer, at temperature 0.2, so no student data goes to a cloud service. Before the expert review we tried seven prompts, including few-shot and step-by-step variants, on up to five local models in 1,156 logged runs. The students in those runs were made up and no person rated them, so they guided our choice but are not part of the evaluation. The real test of version 1 comes next: the expert.

## 9. A landlord judged our e-mails blind.

About 50 seconds. Steps 2 to 4 for the application e-mail. Writing ten e-mails is too much to ask of a busy landlord, so the expert compares pairs instead. For each of 10 real German listings we created two e-mails with the same student details: one from Claude Haiku 5.5, a general chatbot, given the simple request "Write an application e-mail in German for this flat" plus the full listing; and one from Flatty's prompt, version 1, on the local model qwen3:8b. The five profiles: two follow interviewed students, three are made up to vary country, languages and Swiss facts. The expert saw them as A and B, in random order, without knowing which is which, and said which one they would reply to. Our expert, E01, is a private person in the canton of Bern who rents out two rooms.

## 10. The chatbot won on length, but invented facts.

About 50 seconds. The result. In all ten pairs, E01 would rather reply to the chatbot's e-mail, although E01 said they would still reply to Flatty's and answers every application anyway. The reason was length: about 50 words against about 175, and E01 wanted to know more about the person. So version 1 did not reach the threshold for H1. But our fact check found the other side: every one of the chatbot's e-mails invented facts about the applicant: seven a move-in date that suits, three a wish to stay long-term, two a year of birth, one made the applicant a non-smoker without pets. For an exchange student who stays one semester, "long-term" is false, and the landlord finds out at the viewing. Flatty invented nothing, but it dropped facts it was given: 37 of 46 profile details, against 45 for the chatbot.

## 11. A good first e-mail is about the person.

About 50 seconds. Without being asked, E01 commented on every pair, and from that we derived twelve rules for a good first e-mail; here are six. Give your name, age and what you do; your phone and e-mail; the move-in date and how long you stay; that you don't smoke and have no pets; offer to come to the viewing or say who comes; and leave out why you like the flat, which E01 found almost romantic. E01 also rated our reply model's student factors. The residence permit mattered most, because without it the applicant may not stay long; the guarantor, our highest student weight, hardly mattered. And a language barrier did not matter at all, since E01 can translate: H4 is not confirmed. One private landlord is not enough to change the weights, so they stay, and we show them openly.

## 12. Two more versions of the e-mail in two days.

About 50 seconds. Step 5: iteration. Simply giving the model all the facts E01 asked for did not work reliably: version 1 already dropped facts, and in development a residence permit made the model invent how long the applicant had lived in Switzerland. So version 2 focused the model on one paragraph about the student, and Flatty added the other facts as fixed sentences, with a check that name, age and country are there, a retry, and a template as fallback. The tone became warmer: a tester called version 1 "the nothing juice". Version 3 went one step further: the model writes only the personal introduction, two or three sentences, and filters remove invented feelings, repeats and formatting.

## 13. The model writes; rules add the facts.

About 50 seconds. This is a real version 3 e-mail, for a made-up student, Lena. The pink part with the coral bar is the only text the language model wrote: two sentences about the student, warm and natural, which no template can write. Everything with a yellow bar is Flatty's rules: ready-made sentences in English and German that the student adds with one click, such as non-smoker, no pets, coming to the viewing in person, or having lived in a shared flat. The student ticks only what is true, so the e-mail now says everything E01 asked for, and the model cannot invent any of it. Contact details never reach the model. In the user test, no tester found anything wrong or made up.

## 14. Students found Flatty useful and easy to use.

About 45 seconds. Step 4 for the whole prototype: five of the interviewed students tested the online version in video calls, thinking aloud through five tasks: set up the profile, find two flats worth applying to, explain the reply estimate, find a listing with warning signs, and draft an e-mail. All five set up a profile and found flats; all five got an e-mail draft. On the questionnaire: SUS 85, well above the average of 68; usefulness 4.6 and ease of use 4.5 of 5; all four who answered in the session would use Flatty. So H3 is confirmed. H2 could not be tested as planned, because all five testers were in the group that sees the facts; but those who understood the reasons trusted the estimate more, and the one who saw unexplained percentages trusted it less. One tester was critical: the hard part is getting the flat, not finding it, which is exactly why the reply estimate and the e-mail matter most.

## 15. Every test session changed Flatty.

About 30 seconds. The user test was also step 5 for the app: Flatty changed after almost every session. Fourteen problems led to fourteen changes; here are eight. The most important ones: the draft became editable and Apply now copies it and opens the original listing; the percentages behind the estimate became the top three reasons for and against; the e-mail got tips to tick and a warmer tone; the unclear AI summary was replaced by the full description, translated by a neural model; and a data-protection notice with a consent tick was added.

## 16. One list, sorted by who is likely to reply.

About 40 seconds, or switch to a live demo here (about 2 minutes: profile, results, a listing, Apply). The student sets up a short profile: languages, budget, where they study, their Swiss facts and dates. Flatty then shows about 820 listings from the three sources that allow it, filtered and sorted by the chance that the landlord replies. Each card shows the reply level, the scam risk, the commute and the rent, with titles translated into English, and a map. A listing page explains the estimate, and one click on Apply drafts the e-mail in the listing's language with an English version, copies it and opens the original listing.

## 17. Reasons, not just a label.

About 40 seconds. On a listing, Flatty explains itself. Left: the reply likelihood, here 85 percent, likely, with the reasons: the listing mentions students, it's a private landlord, and it's a temporary stay. The weights are our own assumptions, and the page says so and links to every factor. Right: the scam risk, built from red-flag phrases from Swiss police and consumer warnings, such as asking for a deposit before a viewing, plus signals of the listing like a rent far below similar listings, copied text or missing photos. It only warns; the student decides. This follows the design guideline that an AI system should make clear why it did what it did.

## 18. Generative AI for free text, rules for facts.

About 45 seconds. Across the cycle, we sharpened where Flatty uses generative AI. The language model does what it does best: writing, reading and translating free text. It writes the personal introduction of the e-mail, reads the landlord's wishes from the description, for example "no students" or "German speakers only", which are the strongest factors in the reply model, and translates titles. Anything that must be exact uses rules the student can read: the reply likelihood, the scam risk, and the facts in the e-mail. We even replaced a trained text classifier in the scam score with rules, because it changed the risk of only 1 of 813 listings and could not explain itself. All of it runs locally, so no listing or student data goes to a cloud AI service.

## 19. Only where the sites allow it.

About 35 seconds. We checked robots.txt and the terms of ten listing sites. Flatty collects only from the three whose terms allow it, and never works around bot protection. Homegate, ImmoScout24 and WG-Zimmer forbid automated reading, so we built a Chrome extension: on the listing a student has open, after a click, it reads that one page, shows the student what will be sent, and sends only that text, never the link. A Flatfox listing is sent as its link and read from Flatfox's public API. Flatty never opens those sites itself. Landlords' contact details are not stored, old listings are deleted, the language model runs on our own computer, and all interview data is anonymised.

## 20. What we confirmed, and what we changed.

About 50 seconds. To sum up the four hypotheses. H1 was not reached by version 1: the expert preferred the chatbot's longer e-mails in all ten pairs, but every chatbot e-mail invented facts. The comparison did what step 2 is for: it showed what a good first e-mail needs, and version 3 is built to be honest like Flatty's and complete like the chatbot's. H2 could not be tested as planned, but the answers point in its direction, which is why the page now shows reasons instead of percentages. H3 is confirmed. H4 is not: a language barrier didn't matter to our expert, but an e-mail in the listing's language still shows effort, and Flatty writes it for students who don't speak the language.

## 21. Generative AI helps most where it writes, reads and translates free text, together with rules that keep the facts exact.

About 40 seconds. Our answer to the research question: generative AI helps international students most where it writes, reads and translates free text: the personal part of the e-mail, the landlord's wishes, the translations. It works best together with explainable rules that keep the facts, the reply estimate and the scam warnings exact. What we learned: with a small local model, instructions alone did not hold, and moving the facts into fixed sentences, checks and filters made them reliable. Comparing pairs blind got us a busy expert's knowledge quickly. Showing the factors openly lets students judge the advice. And writing in the landlord's language, with a translation, helps both sides. Our limits: a small, similar sample, one expert, our own weights, and a scam score not tested on real scams. If asked what would come next: the paper names a blind comparison of version 3, judged by agencies, property managers and more landlords, and a test with more students (Section 7.3).

## 22. Thank you.

Thank the jury and open for questions. Likely questions to prepare: Why a local model instead of a cloud model? (privacy, no student data to a cloud service; the cost is less reliable instruction-following, which the rules make up for.) Why only one expert? (a real estate agent was planned but could not be interviewed in time; the paper names a wider range of experts as future work.) How do you know the reply weights are right? (we don't yet: they are assumptions, shown openly, to be checked against real replies.) Is the extension legal? (it only does what the student could do by copying the text of one listing, after a click, and stores nothing.)
