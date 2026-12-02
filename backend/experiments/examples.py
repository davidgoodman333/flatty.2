"""Example e-mails for the few-shot variant (P2).

PROVISIONAL: written by the team's AI assistant from the rules in the e-mail prompt, for made-up
listings and students that are not in the test set. Replace them with expert-approved
gold-standard e-mails (paper, Section 4.4) once those exist, and run the tests again.

Each example is (user message in the app's own format, the e-mail the model should write).
The e-mail ends at the closing line, because the app adds the student's name itself.
"""

EXAMPLES = [
    (
        "Listing:\nTitle: Helles WG-Zimmer nahe Bahnhof Bümpliz\nArea: Bümpliz, Bern\nRent: CHF 690 per month\n"
        "Size: 14 m² · 1 room\nAvailable from: 2027-02-01\nListing language: German\n\nApplicant:\n"
        "- Name: Mateo Rossi\n- From: Argentina\n- Studies at: Universität Bern\n- Languages: Spanish, English and German\n"
        "- Guarantor living in Switzerland: yes\n- Swiss phone number: yes",
        "Guten Tag\n\nIch interessiere mich sehr für Ihr Inserat «Helles WG-Zimmer nahe Bahnhof Bümpliz» in Bümpliz.\n\n"
        "Ich heisse Mateo Rossi, komme aus Argentinien und studiere an der Universität Bern. Ich spreche Spanisch, "
        "Englisch und Deutsch. Eine Person mit Wohnsitz in der Schweiz bürgt für mich, und ich habe eine Schweizer "
        "Telefonnummer.\n\nGerne komme ich für eine Besichtigung vorbei und sende Ihnen meine Unterlagen.\n\n"
        "Freundliche Grüsse",
    ),
    (
        "Listing:\nTitle: Furnished studio near Bern main station\nArea: Länggasse, Bern\nRent: CHF 1’150 per month\n"
        "Size: 22 m² · 1 room\nAvailable from: not stated\nListing language: English\n\nApplicant:\n"
        "- From: Japan\n- Studies at: the Bern University of Applied Sciences (BFH)\n- Languages: Japanese and English",
        "Hello,\n\nI am interested in your listing “Furnished studio near Bern main station” in Länggasse.\n\n"
        "I am from Japan and study at the Bern University of Applied Sciences (BFH). I speak Japanese and English.\n\n"
        "I would be glad to come for a viewing and can send you my documents.\n\nKind regards",
    ),
    (
        "Listing:\nTitle: Furnished room in a quiet shared flat\nArea: Breitenrain, Bern\nRent: CHF 780 per month\n"
        "Size: 16 m² · 1 room\nAvailable from: 2027-03-01\nListing language: French\n\nApplicant:\n"
        "- Name: Amina Haddad\n- From: Morocco\n- Studies at: the University of Bern\n- Languages: Arabic, French and English\n"
        "- Someone who can attend viewings on the applicant's behalf: yes\n- Swiss residence permit: yes\n"
        "- Swiss bank account: yes",
        "Hello,\n\nI am interested in your listing “Furnished room in a quiet shared flat” in Breitenrain.\n\n"
        "My name is Amina Haddad. I am from Morocco, study at the University of Bern and speak Arabic, French and "
        "English. I have a Swiss residence permit and a Swiss bank account, and someone can attend a viewing on my "
        "behalf.\n\nI would be glad to come for a viewing and can send you my documents.\n\nKind regards",
    ),
]
