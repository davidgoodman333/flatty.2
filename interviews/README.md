# Interviews

Short interviews (about 20 minutes) with 6–8 international students who searched for a flat in Bern. The form asks what the AI models need, plus the minimum the course asks for in step 1: the problem in the students' own words and at least 10 real inputs.

The form is the Excel workbook [student-interview-form.xlsx](student-interview-form.xlsx). It holds all students in one file and calculates a summary.

## Completed interviews

Six interviews were done between 25 November and 2 December 2026: five with international students (S01 to S05) and one with an expert, a private landlord (E01). The filled-in workbooks are in [completed/](completed/):

| Interview | Workbook |
|---|---|
| Expert E01 | [completed/expert/Flatty_Interviews_E01.xlsx](completed/expert/Flatty_Interviews_E01.xlsx) |
| Student S01 | [completed/student/Flatty_Interviews_S01.xlsx](completed/student/Flatty_Interviews_S01.xlsx) |
| Student S02 | [completed/student/Flatty_Interviews_S02.xlsx](completed/student/Flatty_Interviews_S02.xlsx) |
| Students S03 to S05 | [completed/student/Flatty_Interview isaac.xlsx](<completed/student/Flatty_Interview isaac.xlsx>), [completed/student/Flatty_Student_Interview_Denisa.xlsx](completed/student/Flatty_Student_Interview_Denisa.xlsx), [completed/student/Interview Pieter.xlsx](<completed/student/Interview Pieter.xlsx>) |
| All interviews in one workbook | [completed/Flatty_Interviews.xlsx](completed/Flatty_Interviews.xlsx) |

The results are summarised in the paper, [paper/flatty-paper.html](../paper/flatty-paper.html) (Sections 7.1 and 7.2).

## Before the first interview

The workbook in this folder is an empty template. Copy it to `interviews/data/` and fill in the copy. That folder is in `.gitignore`, so raw interview data never goes to GitHub.

## Sheets

| Sheet | What goes in it |
|---|---|
| Guide | How to use the workbook, the legend, interview tips |
| Interviews | One column per student (S01–S10), 32 questions in rows. Green rows are read out. |
| Applications | One row per flat a student applied to, 12 drop-downs and notes. Most of the interview time goes here. Grey columns N–AC turn the answers into the reply model's facts (`private_landlord`, `shared_flat`, `language_barrier`, `replied`, …) and look up the student's profile and languages on the Interviews sheet. |
| Materials | One row per listing, e-mail, reply or scam message a student shared. Goal: at least 10 across all interviews. |
| Summary | Calculated: sample, search figures, how many students had each profile fact, and reply rates from the applications by landlord type, home type, price, language barrier, timing and profile. |

Yellow cells are for filling in, and most have a drop-down list. Grey cells are calculated. Column D on the Interviews sheet and row 5 on the other sheets are invented examples showing the format; the Summary leaves them out.

## What each part is for

| Section | Questions | Used for |
|---|---|---|
| 0 Setup | Date, interviewer, consent | Paper: method section |
| 1 About | Status, origin, months in Switzerland, planned stay, reading level in German, French, Italian and English | Describing the sample; the language barrier |
| 2 Search | Their story and the hardest part, from abroad or not, weeks, applications, replies | Problem understanding (course step 1); applying from abroad as a possible new factor |
| 3 Profile | Permit, Swiss phone, bank account, guarantor, viewing person, Betreibungsauszug, changes during the search | The student facts in the reply model, plus one possible new factor |
| 4 Applications | One row per flat on the Applications sheet: listing facts, their message language, how fast they applied, outcome, reason given | Checking the reply model's weights |
| 5 Scams | Saw a fake listing; the signs and what happened | Fraud score: real scam examples and warning signs |
| 6 Landlords and trust | Why landlords replied or not; what would make a reply score trustworthy | Factors the model is missing; how to show its result |
| 7 Wrap-up | Willing to test the prototype, quotes, surprises | User test recruitment; paper results |

Ask the trust question before showing Flatty. Ask students to open their e-mails or platform messages before you start on the applications.

The application data is not yet read by `backend/app/ml/train.py`. That script expects listing ids from the database, and the flats students applied to are not in it.

## Privacy

- Never write a student's name, e-mail or phone number in the form. Use the participant code (`S01`, `S02`, …) and keep the list of who is who, and contacts for the user test, somewhere else.
- Remove names, phone numbers, e-mail addresses, street numbers and IBANs from any listing, e-mail or message before saving it in `interviews/data/materials/`.
- Share filled-in files within the group another way than Git, and put only anonymised results in the paper's appendix.
