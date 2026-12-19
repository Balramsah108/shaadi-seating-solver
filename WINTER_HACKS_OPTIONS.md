# Winter Hacks 2026 solo project options

**My pick is Shaadi Seating Solver.** It has a clear winter use case, works with fictional data, and lets you show useful decision-making with one AWS service. If you have only a few hours to build, pick **Fog Mode** and use sample schedules and simulated delays.

Winter Hacks has one public brief, winter and the festive season. These are the organizer’s suggested projects, scoped below for one person. The official deadline is **midnight IST at the end of Sunday, 20 December 2026**. Aim to submit by **8 PM IST**. [Ideas](https://www.wemakedevs.org/aws/winter#ideas) · [Schedule](https://www.wemakedevs.org/aws/winter#schedule)

## Compare your options

| Project | What to build solo | Where AWS fits | What to show in the demo |
| --- | --- | --- | --- |
| **Shaadi Seating Solver** | Generate a seating plan for 20 fictional wedding guests at four tables. Respect capacity and wheelchair access. Prefer warm tables for guests who request them. | Lambda computes the seating plan. | Add a late RSVP and show which existing guest, if any, needs to move. |
| **Fog Mode** | Enter two train legs, a transfer buffer, and a simulated delay. Compare the remaining transfer time against the buffer and show the next train from a sample schedule. | Lambda calculates connection risk and finds the next departure. | Change the example delay from 5 to 25 minutes and show the result switch to **At risk**. |
| **Clear Air Window** | Compare sample air-quality readings for two campus grounds. Display each reading’s source, timestamp, and distance from the ground. Flag stale readings. | Lambda compares readings and flags stale samples. | Show why an older reading needs a freshness warning even if its value looks favorable. |
| **Blanket Run** | Show two collection points, one shelter request, and a **Claim pickup** button. Save claims so they survive a refresh. | Lambda handles claims and DynamoDB stores bundles and claim status. | Open two browser windows and show that a claimed bundle has one assigned volunteer. |
| **Secret Santa, Sorted** | Let one organizer enter six fictional participants and a few forbidden pairings. Generate a valid draw or show that the rules leave no valid draw. | Lambda runs the matching logic. | Show a valid draw that honors exclusions, then an example with impossible rules. |
| **Andaaz Se** | Turn one short cooking recording into a transcript and a recipe card. Keep a link from each recipe step to the relevant transcript excerpt. | Amazon Transcribe converts the audio to text, with S3 storing the sample recording. | Play a short clip and show how a spoken cooking cue becomes a recipe instruction. |

## Shaadi Seating Solver implementation plan

**First milestone.** Open one webpage, load a sample wedding, and click **Generate seating plan**. Four table cards appear with assigned guests and remaining seats. The Python seating logic runs on AWS Lambda. Add late RSVPs once this flow works end to end.

### 1. Set up the project files

| File | What goes in it |
| --- | --- |
| `index.html` | The page, styling, buttons, and browser code. |
| `sample-wedding.json` | Four tables and 20 fictional guests. |
| `seating.py` | Python functions that assign seats and preview a late RSVP. |
| `app.py` | The Lambda handler that serves the page, sample data, and seating results. |
| `README.md` | The problem, setup instructions, and the demo walkthrough. |

### 2. Create the sample wedding

- Give each table an ID, a name, a capacity, and flags for wheelchair access and warmth. Make all four tables seat six. Table A is warm and accessible. Table B is warm. Tables C and D are draughty. Table A is the accessible table in this sample.
- Give each guest an ID, a fictional name, a wheelchair-access requirement, and a warmth preference. Start with five guests who require access and prefer warmth, seven other guests who prefer warmth, and eight guests with neither preference nor requirement.
- Put the tables in A–D order. This makes the demo reproducible. Table A will fill with five guests who require access and one who can move if a late guest requires that seat.

### 3. Write and check the seating logic locally

1. Reject duplicate guest or table IDs, invalid capacities, and missing required fields with a clear error.
2. Process guests who require wheelchair access first. Within each group, process guests who prefer warmth first. Break ties by guest order in the input.
3. For each guest, find tables with a free seat and the access they require. If the guest prefers warmth, try warm tables first. Break ties by table order.
4. Return each guest’s assigned table, the remaining capacity at each table, and any unseated guests with a reason. Run this function with the sample JSON before connecting the browser.

### 4. Build the page and deploy it to Lambda

1. Add **Load sample wedding** and **Generate seating plan** buttons. Show the guest list, four table cards, and an unseated guest list when needed. Show a loading message while generating and a clear error if the request fails.
2. In `app.py`, return the page for `GET /`, sample data for `GET /sample`, and the seating result for `POST /plan`. Have the browser use those same paths. [Lambda request and response format](https://docs.aws.amazon.com/lambda/latest/dg/urls-invocation.html)
3. Zip `app.py`, `seating.py`, `index.html`, and `sample-wedding.json` at the archive root. Upload it to a Python Lambda, set the handler to `app.lambda_handler`, and create a Function URL for the demo. Open it in a browser, load the sample, and confirm the returned assignments appear on the four cards. [Python deployment package](https://docs.aws.amazon.com/lambda/latest/dg/python-package.html) · [Function URL setup](https://docs.aws.amazon.com/lambda/latest/dg/urls-configuration.html)

### 5. Add a late-RSVP preview

1. Add a small form for a new guest’s name, wheelchair-access requirement, and warmth preference. Send the new guest, existing guest list, tables, and current assignments to `POST /preview-rsvp`.
2. Check that the current assignments still respect capacity and access. Look for an open eligible seat using the same table preferences as the original plan. If one is available, propose it with **0 existing guests moved**.
3. Otherwise, look at eligible full tables for an existing guest who can move to an open seat that meets their access requirements. Prefer moves that preserve guests’ warmth preferences. Return the proposed changes with **1 existing guest moved**, or report that the guest needs manual review if no one-move plan fits.
4. Show the proposed move and a short reason. Apply the proposal to the plan in the browser only after the planner selects **Apply change**.

### 6. Run the demo cases

| Case | Expected result |
| --- | --- |
| Generate the sample plan | All 20 guests are seated within table capacities. The five who require access are at Table A. |
| Add a late guest who can use any table | The guest takes an open seat with zero existing guests moved. |
| Add a late guest who requires wheelchair access | The guest can take the seat freed by moving one guest from Table A to Table D. |
| Fill Table A with six guests who require access, then add another | The app reports that the new guest needs manual review. |

If time runs short, finish steps 1–4 and record the working plan generation for submission. If the late-RSVP preview is ready, use the move from Table A to Table D as the main demo moment.

## Build and submit

- **Saturday, 19 December** — Create a fresh repo, add the fictional guest and table data, and get **Generate seating plan** working in the browser through Lambda.
- **Sunday morning** — Test the seating rules and add the late-RSVP preview if the core flow is ready.
- **Sunday afternoon** — Record a roughly 2½-minute demo. Open with the planner’s problem, show a working seating plan and any late-RSVP result, then show where AWS runs the logic.
- **Sunday by 8 PM IST** — Use **Submit project** on the Winter Hacks page and check for a confirmation.

### Submission checklist

- [ ] Public repo with the project built during the event, sample data, and run instructions.
- [ ] Short write-up covering the problem, what you built, and where AWS fits. List any AI coding tools you used.
- [ ] Public or unlisted YouTube demo **under three minutes** that shows the working project and its AWS integration.
- [ ] Repo and video links open while signed out.

[Official submission rules](https://www.wemakedevs.org/aws/winter/rules)
