# Shaadi Seating Solver

Shaadi Seating Solver helps a winter wedding planner assign guests to tables. It enforces table capacity and wheelchair access, and prioritizes warm seats for guests who request them. If a guest RSVPs late, the planner can see whether they fit in an open seat or whether one other guest needs to move.

The demo uses 20 fictional guests and four six-seat tables. Each seating request is computed in Python. The one-page app holds the sample and current plan in the browser.

[Live AWS Lambda demo](https://vnacpcekf7chjnbvm2raxdbnoq0zxroj.lambda-url.us-east-1.on.aws/)

## Run locally

Use Python 3.10 or later. The app uses the standard library.

```powershell
py local_server.py
```

Open [the local planner](http://127.0.0.1:8000). The local server calls the same handler that the AWS Function URL uses. If port 8000 is busy, run `py local_server.py --port 8001`.

Run the Python tests with `py -m unittest discover -s tests -v`. They cover seating constraints, direct and one-move late RSVPs, manual review, and the Lambda request and response format.

### Run through the AWS Lambda emulator

With Docker Desktop running, start the official AWS Python 3.14 image from the project root. Its open-source Runtime Interface Emulator runs the same handler and assets as the ZIP package. [AWS Lambda container testing](https://docs.aws.amazon.com/lambda/latest/dg/python-image.html)

```powershell
docker run --rm --name shaadi-seating-lambda -p 127.0.0.1:9000:8080 --mount "type=bind,source=$((Get-Location).Path),target=/var/task,readonly" public.ecr.aws/lambda/python:3.14 app.lambda_handler
```

In a second terminal, run `py local_server.py --port 8001 --lambda-emulator-port 9000` and open [the emulator-backed planner](http://127.0.0.1:8001). Browser requests now go through the AWS emulator.

## Demo walkthrough

1. Click **Generate seating plan**. Check that all 20 guests are seated. Marigold is the accessible table and all six seats are occupied.
2. In **Late RSVP**, enter `Ravi Khanna`, check **Requires wheelchair access** and **Prefers a warm table**, then click **Preview seating change**. Ravi can sit at Marigold if Riya Sharma moves to Lotus.
3. Click **Apply change**. Ravi appears at Marigold, Riya appears at Lotus, and the planner shows 21 seated guests.
4. Add another guest who requires wheelchair access. The preview reports that manual review is needed because all six seats at Marigold are now occupied by guests who require access.

## Deploy to AWS Lambda

From the project root, create the ZIP package. On macOS or Linux, use `python3` in place of `py`.

```powershell
New-Item -ItemType Directory -Path dist -Force | Out-Null
py -m zipfile -c dist/shaadi-seating-lambda.zip app.py seating.py index.html sample-wedding.json wedding-reception.webp
```

1. Create a Lambda function in your AWS account using the Python 3.14 runtime and a basic Lambda execution role.
2. Upload `dist/shaadi-seating-lambda.zip` and set the handler to `app.lambda_handler`.
3. Create a Function URL. For a public demo of the fictional sample, use auth type **NONE**. The webpage, photo, sample data, and seating routes are served from that same URL.
4. Open the Function URL in a signed-out browser and run the demo walkthrough. Show the Lambda function and the working webpage in the recording. [AWS Python packaging](https://docs.aws.amazon.com/lambda/latest/dg/python-package.html) · [Function URL setup](https://docs.aws.amazon.com/lambda/latest/dg/urls-configuration.html)

## Credits

Project direction comes from the organizer’s suggested Shaadi Seating Solver idea. The implementation was built with Codex, and the wedding photo was generated with OpenAI image generation. [Winter Hacks project ideas](https://www.wemakedevs.org/aws/winter#ideas)

<details>
<summary>Wedding photo generation prompt</summary>

Photorealistic editorial photograph for the right side of a winter Indian wedding seating planner. An intimate evening wedding reception with a beautifully laid ivory table, gold place settings, deep red roses and orange marigolds, warm pillar candles, and out-of-focus strings of amber lights in the background. No people, no writing, no labels, no watermark. Landscape framing, warm burgundy shadows, rich natural textures, elegant and believable, readable at a compact banner crop.

</details>
