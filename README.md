# Dubai Metro Access Assistant

AI-103 capstone web app for first-time Dubai Metro riders. Ask about nol fares, luggage and accessibility, open official RTA sources, and work through a trip-preparation checklist. The app directs riders to RTA for current lift status.

## Run with Docker Compose

Use Docker Compose 2.24 or later. From the project root, start the React UI and FastAPI API together.

```sh
docker compose up --build -d --wait
```

Open http://localhost:8003. Compose loads `.env` if present and defaults to mock mode without it. With `METRO_MODE=live` and a configured AI Studio key, the app uses Google Gemini. To force mock mode, run `METRO_MODE=mock docker compose up -d --wait`. To change the host port, set `METRO_PORT` when starting Compose. After editing `.env`, run `docker compose up -d --force-recreate --wait`. Stop the app with `docker compose down`.

## Run locally in Docker

Build the image and run the mock app without cloud credentials.

```sh
docker build -t metro-assistant .
docker run --rm -p 127.0.0.1:8000:8000 -e METRO_MODE=mock metro-assistant
```

Open http://localhost:8000. Use **Use example question** and **Ask assistant** to try the suitcase and wheelchair scenario. **View sample response** works with the bundled UI even when the API is unavailable. Search the FAQ for `luggage`, `nol` or `wheelchair`.

```sh
curl -fsS http://localhost:8000/healthz
curl -fsS http://localhost:8000/api/chat -H 'Content-Type: application/json' \
  -d '{"question":"Is the lift at Union working right now?"}'
```

Mock chat uses local topic matching and RTA guidance. The app labels mock answers and the UI displays the runtime mode. `/healthz` reports process health and mode.

## Gemini live mode

Copy .env.example to .env if you have no existing configuration. Set METRO_MODE=live, GEMINI_API_KEY and GEMINI_MODEL to an available model ID. Keep credentials on the server. Gemini is the only live provider. Without an API key, supply GOOGLE_CLOUD_PROJECT and GOOGLE_CLOUD_LOCATION and mount Application Default Credentials readable by the container user.

```sh
docker run --rm -p 127.0.0.1:8000:8000 --env-file .env -e METRO_MODE=live \
  --mount "type=bind,src=$HOME/.config/gcloud/application_default_credentials.json,dst=/run/adc.json,readonly" \
  -e GOOGLE_APPLICATION_CREDENTIALS=/run/adc.json metro-assistant
```

## RTA document search in live mode

FastAPI downloads the RTA Metro facilities and rules page, nol card guide, fare tables and Metro brochure PDF. It checks at startup and hourly while running. Each source is refreshed after seven days. Failed downloads retain the previous passages and retry on the next check. The Compose volume `rta-index` persists the SQLite index across restarts. Check [index status](http://localhost:8003/api/index) for passage counts and last successful download times in Unix seconds. The keys luggage, tap, fares and access refer to those four documents respectively.

To refresh immediately, run `docker compose exec app python -m app.retrieval`. Use `docker --context default compose` if Docker Desktop is unavailable and you use the system engine.

SQLite FTS5 ranks English keyword matches. Gemini receives the question, up to six web passages, three PDF passages and the curated summaries in `shared/sources.json`. The summaries and FAQ require manual updates. Python resolves the selected passage IDs to official URLs and PDF pages. Citation validation checks IDs, not the accuracy of generated claims. The brochure is historical and download timestamps do not indicate publication dates. Live lift checks use local contact guidance. Mock mode runs without downloads.

## Modules and ownership

| Owner | Module |
| --- | --- |
| Aditya Venkat | `frontend/src/main.tsx`, `chat.ts`, and `shared/sample-chat.json` |
| Joanna Aldrin | RTA metadata in `shared/sources.json`, FAQ data, and RTA reference documents |
| Bapodra Raj Satish | `app/main.py`, API contract, and `app/gemini.py` |
| Keshav Krishna Rathi | `frontend/src/Faq.tsx`, Dockerfile and local setup |
| Kartik Ambalal | `app/checklist.py`, checklist tests, and [demo comparison worksheet](evaluation/demo.md) |

## Checks

```sh
docker build --target test -t metro-assistant:test .
docker run --rm metro-assistant:test
sh tests/docker-smoke.sh
```

Run only the checklist tests with `docker run --rm metro-assistant:test python -m pytest -q tests/test_checklist.py`. The smoke script starts a temporary container on a random loopback port, checks the UI and API, then stops it.

## FAQ and Gemini evaluation

Use the 16 cases in evaluation/questions.json. The FAQ baseline runs locally. The optional Gemini run uses the same authentication as chat and evaluates a separate answer-generation prompt over fixed evidence. It does not exercise the app checklist. The cloud run sends the cases to Google and may incur charges.

```sh
docker build --target evaluation -t metro-assistant:eval .
docker run --rm metro-assistant:eval --baseline-only > evaluation/results-faq.json
docker run --rm --env-file .env metro-assistant:eval > evaluation/results-cloud.json
```

Score answers manually using the case keys. Source matches alone cannot establish correctness. Use --score-existing and --review with a provider-to-case mapping containing answer and score (0, 0.5 or 1). Refresh shared/sources.json, shared/faq.json and the evaluation keys together when guidance changes.

## Demo cost assumptions

Open [the interactive monthly estimate](evaluation/cost.html) in a browser. The example assumes 10,000 interactions, 20% local handling, 600 input and 100 output tokens per AI call, and a $10 hosting allowance. Replace assumptions with measured traffic, usage and a hosting quote before budgeting. Standard Gemini 3.5 Flash-Lite rates come from [Google pricing](https://ai.google.dev/gemini-api/docs/pricing#gemini-3.5-flash-lite). The app sends the question and four excerpts as text. It builds links and checklist items locally. The evaluation script uses a different prompt, so its token counts cannot establish live app costs.
