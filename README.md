# Dubai Metro Access Assistant

AI-103 capstone web app for first-time Dubai Metro riders. Ask about nol fares, luggage and accessibility, open official RTA sources, and work through a trip-preparation checklist. The app directs riders to RTA for current lift status.

## Run with Docker Compose

Use Docker Compose 2.24 or later. From the project root, start the React UI and FastAPI API together.

```sh
docker compose up --build -d --wait
```

Open http://localhost:8003. Compose loads `.env` if present and defaults to mock mode without it. With `METRO_MODE=live` and a configured AI Studio key, select **Google Gemini**. To force mock mode, run `METRO_MODE=mock docker compose up -d --wait`. To change the host port, set `METRO_PORT` when starting Compose. After editing `.env`, run `docker compose up -d --force-recreate --wait`. Stop the app with `docker compose down`.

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

## Live Foundry setup

1. In a Microsoft Foundry project, deploy a model that supports the Responses API, prompt-agent tool calling, and the selected knowledge tool. Copy the project endpoint from the portal. Give the app’s Entra service principal the Azure AI User role scoped to the project or an equivalent data-plane role that can invoke the agent. An administrator can provision the project and assign roles separately. [Foundry roles](https://learn.microsoft.com/azure/ai-foundry/concepts/rbac-azure-ai-foundry?view=foundry)
2. Upload only `foundry/luggage.md`, `access.md`, `fares.md`, and `contact.md` to a dedicated Blob container. Enable the Azure AI Search managed identity and grant it Storage Blob Data Reader on that container. In Foundry IQ, create a Blob knowledge source and knowledge base backed by Azure AI Search. Verify the indexer imported all four documents and test retrieval. [Blob knowledge source setup](https://learn.microsoft.com/azure/search/agentic-knowledge-source-how-to-blob)
3. Create a Foundry prompt agent, attach the Foundry IQ knowledge base through the project’s supported connection, and add the local function using [foundry/function.json](foundry/function.json). Paste [foundry/instructions.md](foundry/instructions.md) into the agent instructions. Give the knowledge base caller Search Index Data Reader at the appropriate scope and configure Entra authentication on the Search connection. [Foundry IQ and agent tutorial](https://learn.microsoft.com/azure/search/agentic-retrieval-how-to-create-pipeline) · [Function calling](https://learn.microsoft.com/azure/foundry/agents/how-to/tools/function-calling)
4. In the playground, check that search evidence produces native citations pointing to the official source URLs or the indexed filenames. If citations point to full Blob URLs, set `RTA_BLOB_BASE_URL` to the verified container URL with no SAS token. The backend maps each known source to its public RTA link. A response without recognized evidence displays a source gap.
5. Copy `.env.example` to `.env`, set the Foundry endpoint and agent name, and fill in the Entra tenant, client ID, and secret. Pass the file at runtime.

```sh
docker run --rm -p 127.0.0.1:8000:8000 --env-file .env -e METRO_MODE=live metro-assistant
```

In live mode, use the example question to verify the agent retrieves luggage and accessibility guidance, calls the checklist function with both booleans set, and returns linked sources. Ask about the Union lift to verify the app routes current-status questions directly to RTA.

## Modules and ownership

| Owner | Module |
| --- | --- |
| Aditya Venkat | `frontend/src/main.tsx`, `chat.ts`, and `shared/sample-chat.json` |
| Joanna Aldrin | RTA metadata in `shared/sources.json`, FAQ data, and Blob input documents |
| Bapodra Raj Satish | `app/main.py`, API contract, and `app/foundry.py` |
| Keshav Krishna Rathi | `frontend/src/Faq.tsx`, Dockerfile and local setup |
| Kartik Ambalal | `app/checklist.py`, checklist tests, and [demo comparison worksheet](evaluation/demo.md) |

React sends `POST /api/chat` with a `question` string. FastAPI returns `answer`, `citations` and `checklist`. It validates foundry tool arguments, runs the checklist builder locally, and submits the tool result through the same agent response chain. Source metadata and sample content are shared JSON. To update the corpus, update the corresponding Blob document and evaluation key alongside the metadata.

## Checks

```sh
docker build --target test -t metro-assistant:test .
docker run --rm metro-assistant:test
sh tests/docker-smoke.sh
```

Run only the checklist tests with `docker run --rm metro-assistant:test python -m pytest -q tests/test_checklist.py`. The smoke script starts a temporary container on a random loopback port, checks the UI and API, then stops it.

## Foundry versus Gemini

The evaluation uses 16 fixed questions, one RTA evidence set and a shared answer key. The FAQ baseline uses the same keyword matching as the UI and a fixed search query for each case. The Foundry and Gemini prompts receive identical excerpts. Use a separate evaluation prompt agent without retrieval or tools so the live app’s retrieval and checklist do not affect the model comparison. Set `FOUNDRY_AGENT_NAME` to the evaluation agent in a separate runtime environment file for the run.

```sh
docker build --target evaluation -t metro-assistant:eval .
docker run --rm metro-assistant:eval --baseline-only > evaluation/results-faq.json
```

For the cloud run, enable Vertex AI, grant the calling Google identity Vertex AI User access in the evaluation project, and use Application Default Credentials. Set `GOOGLE_CLOUD_PROJECT`, `GOOGLE_CLOUD_LOCATION`, and `GEMINI_MODEL` in the evaluation environment file along with the Foundry/Entra variables. Mount an ADC file from your authorized Google identity. [Google Gen AI SDK](https://docs.cloud.google.com/python/docs/reference/vertexai/latest) · [ADC setup](https://cloud.google.com/docs/authentication/provide-credentials-adc)

```sh
docker run --rm --env-file .env.eval \
  --mount "type=bind,src=$HOME/.config/gcloud/application_default_credentials.json,dst=/run/adc.json,readonly" \
  -e GOOGLE_APPLICATION_CREDENTIALS=/run/adc.json \
  metro-assistant:eval > evaluation/results-cloud.json
```

Results include latency, token counts when supplied, and citation precision, recall and exact source-set match against the key. Model cost stays null unless you supply `--rates /path/rates.json` with USD per million tokens, keyed by provider and returned model name, for example `{"gemini":{"MODEL":{"input":0,"output":0}}}` as a schema example. Use published prices for an actual estimate. Estimates cover model tokens only.

Correctness stays null until a reviewer scores the actual answer against the key. For each provider and case ID use `{"answer":"exact captured answer","score":1}`, with 1 for correct, 0.5 for partial, and 0 for incorrect. Mount the results and review files and run `--score-existing /path/results-cloud.json --review /path/review.json` to attach scores without calling either model again. Keep captured Mahboub and S’hail outputs in the demo worksheet when running the separate product comparison.

## Switch chat providers

Choose **Microsoft Foundry** or **Google Gemini** under **AI provider**. The API also accepts an optional `provider` field with value `foundry` or `gemini`. Requests that omit it use Foundry. Mock mode uses local guidance for both selections.

In live mode, Foundry uses Foundry IQ and its checklist tool. Gemini selects relevant passages from the bundled RTA corpus through Vertex AI. The app returns those passages with official links and builds the checklist from the rider needs Gemini identifies. Live lift questions use the same RTA confirmation response for either provider.

To enable both live providers, fill in the Azure and Google variables in `.env`, set up Google Application Default Credentials (ADC) as described above, and mount the ADC file into the app container. The file must be readable by the app's container user (UID 10001). Keep it private on the host. A Foundry-only run needs no Google credential mount.

```sh
docker run --rm -p 127.0.0.1:8000:8000 --env-file .env -e METRO_MODE=live \
  --mount "type=bind,src=$HOME/.config/gcloud/application_default_credentials.json,dst=/run/adc.json,readonly" \
  -e GOOGLE_APPLICATION_CREDENTIALS=/run/adc.json metro-assistant
```

### Use a Google AI Studio key for Gemini chat

Set `METRO_MODE=live`, `GEMINI_API_KEY` to the actual AI Studio key value, and `GEMINI_MODEL` to a model ID available to your key. Then build and run Docker with `--env-file .env` and select **Google Gemini**. This path uses the Gemini Developer API. Without a key, the chat uses the Vertex AI configuration above. The evaluation script continues to use Vertex AI.
