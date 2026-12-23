# gop-resume

A Chinese-language resume-writing skill for university students preparing for their first internship.

It helps turn coursework, projects, competitions, part-time work, and campus activities into clear, evidence-grounded resume entries. It can suggest plausible internship directions from a student's actual experience, explain the fit, and reshape the resume after the student chooses a direction.

## What it does

- Draft a useful first version from a short description or project material.
- Ask focused, optional follow-up questions when an answer would materially improve the resume.
- Distinguish team outcomes from the student's confirmed contribution.
- Suggest role directions from the work the student actually did.
- Reorder and rewrite the first project highlights for a selected role.
- Keep a fixed seven-section resume structure.
- Search a small local terminology library to help users recall relevant tools and methods, then confirm their actual use.
- Export an A4 PDF when requested, or save a text draft when essential details are missing.

## Use

Install the first-internship-resume directory as a skill in a compatible agent host. Invoke it by its name, gop简历, or describe a resume or internship-direction task. The host must support the skill's question interaction for native choice cards. Without cards, the skill falls back to numbered questions in chat.

The Python utilities use only the standard library. PDF export requires Microsoft Edge, Google Chrome, or Chromium to be installed.

## Repository layout

- first-internship-resume/SKILL.md contains the workflow and writing rules.
- first-internship-resume/references/ contains the role terminology cards, examples, delivery guidance, and interview prompts.
- first-internship-resume/scripts/ contains local retrieval and resume export helpers.
- first-internship-resume/tests/ contains offline checks for retrieval and PDF export.

Run the checks with:

    python -m unittest discover -s first-internship-resume/tests -v

## Privacy and evidence

This project does not need a user's name, phone number, or email to draft resume content. Personal details should only be added when the user provides them for the current task. Project descriptions, metrics, tools, dates, and individual contributions should remain within the evidence the user provides or confirms.

The included terminology library gives candidate wording. It is not evidence that a user has used a tool or performed an action.

## License

MIT. See LICENSE.