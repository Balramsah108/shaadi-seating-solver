# Shaadi Seating Solver

Shaadi Seating Solver assigns 400 winter wedding guests to 41 tables. It reserves warm seats for guests who need them, such as grandparents, respects wheelchair access and table capacity, and keeps two named guests at separate tables. With 346 guests requesting or requiring warmth and only 260 warm seats, the planner shows how many preferences remain unmet.

The demo uses fictional guest data and includes a smaller 20-guest sample. Each request runs in Python on AWS Lambda. The browser holds the current plan for the session.

Every table lists numbered seats such as **S1** and **S2**. An assigned seat stays reserved when a guest steps away. Late RSVP previews show the exact table and seat for each arrival and each proposed move. Guests staying at the same table keep their seat numbers.

[Live AWS Lambda demo](https://vnacpcekf7chjnbvm2raxdbnoq0zxroj.lambda-url.us-east-1.on.aws/)

## Run locally

Use Python 3.10 or later. The app uses the standard library.

```powershell
py local_server.py
```

Open [the local planner](http://127.0.0.1:8000). The local server calls the same handler that the AWS Function URL uses. If port 8000 is busy, run `py local_server.py --port 8001`.

Run the Python tests with `py -m unittest discover -s tests -v`. They cover seating constraints, late guests and families, multi-person reassignments, manual review, and the Lambda request and response format.

### Run through the AWS Lambda emulator

With Docker Desktop running, start the official AWS Python 3.14 image from the project root. Its open-source Runtime Interface Emulator runs the same handler and assets as the ZIP package. [AWS Lambda container testing](https://docs.aws.amazon.com/lambda/latest/dg/python-image.html)

```powershell
docker run --rm --name shaadi-seating-lambda -p 127.0.0.1:9000:8080 --mount "type=bind,source=$((Get-Location).Path),target=/var/task,readonly" public.ecr.aws/lambda/python:3.14 app.lambda_handler
```

In a second terminal, run `py local_server.py --port 8001 --lambda-emulator-port 9000` and open [the emulator-backed planner](http://127.0.0.1:8001). Browser requests now go through the AWS emulator.

## Demo walkthrough

### Compare late-family seating options

1. Open the **400-guest wedding** and select **Generate seating plan**. All 400 guests have seats. Show that all 40 guests needing warmth and all 24 guests needing wheelchair access are seated at eligible tables, and that Uncle Mahesh and Uncle Suresh are at separate tables.
2. Open **Seat a late family together**, click **Use sample family**, then select **Preview seating change**.
3. Compare **Fewest moves**, which seats all four at a courtyard table with zero moves, and **Warm family table**, which seats them together in the heated hall with four moves. Select the warm option to review who would move and where. The impact on other warmth preferences appears in the preview.
4. Select **Apply change**. The plan now seats 404 guests. The Lambda solver minimizes existing guest moves while enforcing wheelchair access, required warmth, capacity, and the separation rule. Later RSVPs preserve already confirmed families at their chosen tables.

### Seat one late guest who requires wheelchair access

1. Open the **20-guest sample** and click **Generate seating plan**. Marigold is the accessible table and all six seats are occupied.
2. In **Late RSVP**, enter `Ravi Khanna`, check **Requires wheelchair access** and **Prefers a warm table**, then click **Preview seating change**. Ravi can sit at Marigold if Riya Sharma moves to Lotus.
3. Check the proposed seat numbers for Ravi and Riya, then click **Apply change**. Ravi appears at Marigold, Riya appears at Lotus, and the planner shows 21 seated guests.
4. Add another guest who requires wheelchair access. The preview reports that manual review is needed because all six seats at Marigold are now occupied by guests who require access.

## Deploy to AWS Lambda

From the project root, create the ZIP package. On macOS or Linux, use `python3` in place of `py`.

```powershell
New-Item -ItemType Directory -Path dist -Force | Out-Null
py -m zipfile -c dist/shaadi-seating-lambda.zip app.py seating.py seating_assignment.py party_seating.py wedding_demo.py index.html sample-wedding.json wedding-reception.webp
```

1. Create a Lambda function in your AWS account using the Python 3.14 runtime and a basic Lambda execution role. Set memory to 256 MB and the timeout to 15 seconds for the full-wedding preview.
2. Upload `dist/shaadi-seating-lambda.zip` and set the handler to `app.lambda_handler`.
3. Create a Function URL. For a public demo of the fictional sample, use auth type **NONE**. The webpage, photo, sample data, and seating routes are served from that same URL.
4. Open the Function URL in a signed-out browser and run the demo walkthrough. Show the Lambda function and the working webpage in the recording. [AWS Python packaging](https://docs.aws.amazon.com/lambda/latest/dg/python-package.html) · [Function URL setup](https://docs.aws.amazon.com/lambda/latest/dg/urls-configuration.html)

## Credits

Project direction comes from the organizer’s suggested Shaadi Seating Solver idea. The implementation was built with Codex, and the wedding photo was generated with OpenAI image generation. [Winter Hacks project ideas](https://www.wemakedevs.org/aws/winter#ideas)

<details>
<summary>Wedding photo generation prompt</summary>

Photorealistic editorial photograph for the right side of a winter Indian wedding seating planner. An intimate evening wedding reception with a beautifully laid ivory table, gold place settings, deep red roses and orange marigolds, warm pillar candles, and out-of-focus strings of amber lights in the background. No people, no writing, no labels, no watermark. Landscape framing, warm burgundy shadows, rich natural textures, elegant and believable, readable at a compact banner crop.

</details>
