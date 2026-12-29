# Making Seamline easier to use: evidence, audit, plan, results

December 2026. Research first, then a plan, then the changes. Every change below names the finding behind it, and
the last section says what we still don't know.

## 1. What the research says

| Finding | Source | How sure |
|---|---|---|
| Help with spelling and grammar on a resume led to **8% more hires**, with no sign that employers were less satisfied | Wiles, Munyikwa and Horton, [NBER 30886](https://www.nber.org/papers/w30886) ([Management Science](https://doi.org/10.1287/mnsc.2024.04528)) | Strong: a randomised field experiment, about 481,000 people. One online job market |
| Feedback works by how much it tells you: detailed feedback d = 0.99, corrections 0.46, praise or punishment 0.24 | Wisniewski, Zierer and Hattie 2020, [435 studies](https://doi.org/10.3389/fpsyg.2019.03087) | Strong on average; varies a lot. About learning, not resumes |
| Filling in a form, people often ignore errors shown right away; they're in "completion mode". The message belongs beside the box and should say how to fix it | Bargas-Avila et al. 2007, [Interacting with Computers 19](https://doi.org/10.1016/j.intcom.2007.01.003); Seckler et al. 2014, [CHI, N = 65](https://research.google.com/pubs/archive/42513.pdf) | Good: small experiments (77 and 90 people, then 65). They disagree on timing: the 2007 paper favours showing errors once the whole form is done, while a [2009 test](https://alistapart.com/article/inline-validation-in-web-forms/) favours each box as you leave it. A resume has no "done" moment, so we do both: after you leave the box, and again at the download |
| Recruiters' first look goes to name, job titles, employers and dates, for about 7 seconds. Crowded pages, long sentences and several columns did badly | TheLadders [2012](https://www.bu.edu/com/files/2018/10/TheLadders-EyeTracking-StudyC2.pdf) and [2018](https://csuglobal.edu/sites/default/files/blog-files/theladders-eyetracking-studyc2.pdf) | Weak to fair: a company's own study, 30 recruiters in 2012, not peer reviewed |
| Time spent on Experience and Education helps predict whether a recruiter says yes | Pina et al. 2023, [MAKE 5(3)](https://doi.org/10.3390/make5030038) | Fair: peer reviewed, early results |
| Many options are **not** bad by themselves (average effect near zero). They hurt when people don't know what they want or the options are hard to compare | Scheibehenne et al. 2010, [doi](https://doi.org/10.1086/651235); Chernev et al. 2015, 99 observations, [summary](https://www.kellogg.northwestern.edu/faculty/research/detail/2015/when-product-assortment-leads-to-choice-overload-a-conceptual) | Strong: two meta-analyses |
| People try harder when they can see they've already started, and as they get closer | Nunes and Drèze 2006, [doi](https://doi.org/10.1086/500480) | Good. Easy to misuse, so we only count real progress |
| "Are you sure?" soon gets a reflex yes. Undo protects people better | Raskin, [A List Apart](https://alistapart.com/article/neveruseawarning) | Expert argument, not an experiment |
| Without feedback, people give up on a page after about 2 seconds; a progress sign stretches that | Nah 2004, [A study on tolerable waiting time](https://aisel.aisnet.org/amcis2003/285) | Fair: old, and phones have changed habits |
| Simple, familiar pages look better to people within 50 milliseconds | Tuch et al. 2012, [IJHCS](https://research.google/pubs/pub38315/) | Good: lab experiments |
| One expert review finds only 20 to 51% of usability problems | Nielsen and Molich 1990, [CHI](https://blogs.fu-berlin.de/hci2023/files/2023/06/Nielsen-and-Molich-1990-Heuristic-evaluation-of-user-interfaces.pdf) | Good. It is why section 5 matters |
| One property-based test catches about 50 times as many seeded faults as an average unit test | [OOPSLA 2025](https://doi.org/10.1145/3764068), 40 Python projects | Good |

## 2. What the audit found

Measured on 29 December 2026: 12 pages on a desktop and a phone, plus a walk through every main task.

| Problem | Why it matters |
|---|---|
| The resume check ignored spelling | The one kind of help with experimental proof behind it |
| It named a problem but left you to find the line | Low-information feedback |
| No check on the email box: `gmial.com` went straight onto the PDF | An employer's reply never arrives |
| Lines from our sample could stay in a real resume, unnoticed | False claims in someone's name |
| "4 of 7 sections": optional ones held people below 100% | Progress that can't be finished |
| Premium templates said so only in a tooltip, then stopped you at the download | A nasty surprise after the work is done |
| Opening an example asked "are you sure?", then deleted your draft for good | Data loss |
| When the server didn't answer, the preview went stale without a word | People trust a wrong page |
| Phones had no way to change page language | Missing feature |
| Fonts weighed 880 KB; the desktop preview loaded another 600 KB per weight | Slow and costly on mobile data |
| 7 accessibility faults; arrow keys did nothing in tabs and pickers | Keyboard and screen reader users |
| Half an emoji in pasted text broke the Word download | Found by the new tests |

## 3. The plan, in order of expected benefit, and what was built

1. **Spelling help** with a one-press fix: about 490 slips that are never right, doubled words, spacing and product
   names. A short certain list, so names and places are never flagged. `static/js/spelling.js`
2. **Every finding goes to its line** and says why it matters. Three at a time, biggest gain first. `static/js/review.js`
3. **Problems beside the box, after you leave it**, never while you type: email typos (with the fix), phone, links, and
   an end date before its start.
4. **"Before you send it"** at the download button: sample text, a bad email, spelling. It warns and never blocks.
5. **First glance**: fades the page to what recruiters look at first.
6. **One line of advice per template**, and "Not sure? Stay with this one." Premium is stated the moment you pick one.
7. **Honest progress**: only essential sections count, so 100% can be reached.
8. **Undo instead of "are you sure?"**, also when an example replaces your draft.
9. **The preview says when it's behind** and catches up by itself. The editor shows its frame while it loads.
10. **Lighter pages**: small fonts cut from the print fonts, so lines still break where the PDF breaks them.
11. **Keyboard and phone**: arrow keys in pickers and tabs, bigger buttons, page language and paper size on phones.
12. **Tests that look for trouble**: hundreds of invented documents and files on every run, and a browser check of
    accessibility, script errors and page weight on GitHub.

Left out on purpose: fake progress, countdowns, made-up popularity numbers, or anything that hides the free choice.

## 4. Results

| Measure | Before | After |
|---|---|---|
| Home page, first visit on a phone | 1,191 KB | 585 KB |
| Editor, first visit on a phone | 887 KB | 487 KB |
| Editor shows something on slow 3G-like mobile data | 3.2 s | 1.6 s |
| Accessibility faults a machine can find | 7 | 0 |

Speed is from one run on a simulated slow phone (1.6 Mbit/s, 300 ms delay, processor slowed four times), so read it as
about half, not to the decimal.

## 5. What we don't know: test it with five people

None of this proves that *Seamline's* users do better. Only watching them does. An afternoon with five people applying
for jobs, each alone, thinking aloud, on their own phone. Don't help. Note where they stop.

1. "Get your current resume into this site." (Goal: 2 minutes)
2. "Make it better, using whatever the site offers." (Do they press a finding? Do they notice First glance?)
3. "Here is a job post. Fit your resume to it."
4. "Download it as if you were about to send it." (Do they read "Before you send it"?)
5. "What would you pay for here, and what is free?" (They should be able to say.)

Then ask the ten questions of the System Usability Scale (SUS). About 68 is average; fix whatever stopped two or more
people, and test again with five new ones.
