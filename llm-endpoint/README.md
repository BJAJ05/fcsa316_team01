# AI-assisted learning (US-10 and US-11)

The browser calls Django with its normal JWT. Django checks classroom ownership or submission ownership and sends the required educational context to the internal FastAPI service. FastAPI forwards one bounded request to the Gemini Developer API and returns plain text or validated structured drafts. The gateway has one worker and one replica, with no database, host port, or ingress. PostgreSQL remains the source of truth for grades and questions.

- [US-10](https://github.com/BJAJ05/fcsa316_team01/issues/11) — **AI тайлбар авах** appears for incorrect and omitted answers in submission results. While an assignment is open, Django returns fixed study guidance and calls neither the gateway nor Gemini. For a closed assignment, Django sends the question and answer key. It includes a selected, teacher-authored option for multiple choice and only the answer status for fill-in. The student's typed answer and account fields stay in Django. A teacher reopening the assignment during generation causes Django to return the fixed guidance.
- [US-11](https://github.com/BJAJ05/fcsa316_team01/issues/12) — **AI ашиглан асуулт үүсгэх** provides one to three editable drafts in the normal question form. Django checks the assignment lock before and after generation and validates drafts with the existing creation serializer. Teachers review the content and answer key, then save or discard each draft. Saving uses the normal question-creation endpoint, which checks the lock again.

## APIs

The Django endpoints require the existing JWT and use localized DRF errors.

| Request | JSON body | Success |
| --- | --- | --- |
| `POST /api/submissions/42/questions/17/explain/` | none | `{"explanation":"Асуултын нөхцөлийг дахин уншаарай."}` |
| `POST /api/assignments/12/generate-questions/` | `{"topic":"Квадрат тэгшитгэл","kind":"fill_in","difficulty":"medium","count":1}` | `{"questions":[{"kind":"fill_in","text":"x² = 0 бол x хэд вэ?","points":1,"choices":[],"correct_answer":"0"}]}` |

The explanation URL uses the question ID already present in the student's submission results. Question kinds are `multiple_choice` and `fill_in`. Difficulty is `easy`, `medium`, or `hard`. Existing score and submission endpoints keep their normal behavior if AI generation fails.

The private service accepts `POST /generate` with `purpose`, `prompt`, and `response_format`. Use `text` with `explanation` and `json` with `question_variations`. Example:

```json
{"purpose":"explanation","prompt":"2 + 2 яагаад 4 болохыг монголоор тайлбарла.","response_format":"text"}
```

A successful response has `{"text":"Хоёр дээр хоёрыг нэмэхэд дөрөв болно.","model":"gemini-3.1-flash-lite"}`. For structured generation, `text` contains JSON with a `questions` array. The provider receives a server-defined schema and token cap. Clients cannot set the model, provider URL, tools, or system instructions.

The gateway returns `{"error":{"code":"rate_limited","message":"AI service is temporarily unavailable."}}` on a rate limit. Statuses are 400 for invalid input, 413 for oversized input, 429 for rate or concurrency limits, 502 for unusable provider output (including blocked or truncated responses), 503 for missing configuration or an unavailable provider, and 504 for timeouts. A 429 includes `Retry-After`. `GET /healthz` checks the running HTTP process and `GET /readyz` checks local configuration. Both use zero Gemini quota. Readiness cannot verify key validity or provider quota.

## Local development and configuration

1. Create a Gemini Developer API key in [Google AI Studio](https://aistudio.google.com/app/apikey) for a project on the free tier.
2. From the repository root, copy `.env.example` to the ignored `.env`. Set `GEMINI_API_KEY` there and change `LLM_ENABLED` to `true`. Keep the Gemini key out of `backend/.env`, source control, and GitHub Actions.
3. Run `docker compose --profile ai up -d --build` and open `http://localhost:8080`. Within Compose, Django reaches `http://llm-endpoint:8080/generate` over a network shared with the gateway. Run `docker compose up -d --build` with AI disabled for the regular LMS.

| Variable | Default | Scope |
| --- | --- | --- |
| `GEMINI_API_KEY` | empty | Gateway only |
| `GEMINI_MODEL` | `gemini-3.1-flash-lite` | Gateway only |
| `GEMINI_TIMEOUT_SECONDS` | `20` (maximum 20, connect timeout 3) | Gateway only |
| `LLM_REQUESTS_PER_MINUTE` / `LLM_REQUESTS_PER_DAY` | `4` / `20` | Gateway, rolling windows |
| `LLM_MAX_CONCURRENT_REQUESTS` | `1` | Gateway, excess requests fail immediately |
| `LLM_MAX_PROMPT_LENGTH` | `6000` characters | Gateway, also bounds JSON body bytes |
| `LLM_ENABLED` | `false` | Django |
| `LLM_ENDPOINT_URL` | empty in Django, set by Compose and Kubernetes | Django |
| `LLM_TIMEOUT_SECONDS` | `24` (greater than 20, at most 26) | Django |

Django throttles AI actions at three requests per user per minute within its local cache. With multiple Gunicorn workers and Kubernetes replicas that rate is approximate. The single gateway enforces its own centralized rolling limits for outbound calls. In-memory counters reset on restart. Google's free-tier limits and model availability depend on the project and region. Check Google AI Studio for the project's limits. The service never retries automatically, enables paid tools, or switches models. A billable Google project may incur charges for its selected model. [Gemini model](https://ai.google.dev/gemini-api/docs/models/gemini-3.1-flash-lite) · [Pricing](https://ai.google.dev/gemini-api/docs/pricing#gemini-3.1-flash-lite) · [Rate limits](https://ai.google.dev/gemini-api/docs/rate-limits) · [GenerateContent API](https://ai.google.dev/api/generate-content) · [Structured output](https://ai.google.dev/gemini-api/docs/structured-output)

Use only synthetic educational content and adult demo users in an eligible region. Teacher-provided question content, answer keys for closed exercises, and generation topics are sent to Google. Keep names, credentials, and private data out of that content. Google may use free-tier prompts and responses to improve its products. The service logs neither prompts nor provider response bodies. [Gemini API terms](https://ai.google.dev/gemini-api/terms) · [Available regions](https://ai.google.dev/gemini-api/docs/available-regions)

## Deploy with GHCR and Argo CD

1. Merge the reviewed US-10/US-11 pull request into `main` and wait for **Build and Publish Images** to succeed. This workflow publishes `backend`, `frontend`, and `llm-endpoint` under `ghcr.io/bjaj05/fcsa316_team01/`, each with `1.0` and the Git commit SHA.
2. Verify the image tags and your cluster's pull permissions. For example, run `docker manifest inspect ghcr.io/bjaj05/fcsa316_team01/llm-endpoint:<commit-sha>` with authorized registry access. Check the backend and frontend images the same way.
3. Create the Secret manually in `lms` with the following Bash commands. Keep it outside the Argo CD Git source and any application manifests.

   ```bash
   read -rsp "Gemini API key: " GEMINI_API_KEY
   echo
   printf '%s' "$GEMINI_API_KEY" | \
     kubectl -n lms create secret generic llm-secret \
       --from-file=GEMINI_API_KEY=/dev/stdin \
       --dry-run=client -o yaml | kubectl apply -f -
   unset GEMINI_API_KEY
   ```

4. Refresh and sync the existing Argo CD application pointed at `k8s/` with destination namespace `lms`. The manifests follow the repository convention of inheriting the destination namespace. Kubernetes exposes the gateway on the internal ClusterIP only. Its ingress policy permits same-namespace backend pods. Existing egress restrictions, if any, must allow DNS and HTTPS to `generativelanguage.googleapis.com`.
5. The manifests use the mutable `1.0` convention with `imagePullPolicy: Always`. For later releases that update tags without changing pod templates, restart the affected deployments after publishing and syncing. If Argo CD self-healing reverts manual template annotations, use its restart action or commit matching immutable SHA tags in the deployment manifests. A Secret change requires restarting `llm-endpoint` because the key is read at pod start.

   ```bash
   kubectl -n lms rollout restart deployment/llm-endpoint deployment/lms-backend deployment/lms-frontend
   kubectl -n lms rollout status deployment/llm-endpoint
   kubectl -n lms rollout status deployment/lms-backend
   kubectl -n lms rollout status deployment/lms-frontend
   kubectl -n lms get pods,svc
   ```

6. Verify gateway readiness from an authorized backend pod. This makes no provider call.

   ```bash
   kubectl -n lms exec deployment/lms-backend -- python -c \
     'from urllib.request import urlopen; print(urlopen("http://llm-endpoint:8080/readyz", timeout=3).status)'
   ```

7. Test both stories in the UI with synthetic content. Submit a wrong answer and check fixed guidance while open, then close the exercise and request an explanation. For teacher generation, use a separate assignment without submissions, edit a draft, and save it explicitly.

The gateway starts at 50m CPU and 64 MiB requested, with limits of 250m CPU and 128 MiB. The Uvicorn process used about 50 MiB of resident memory during a local probe-only container run. Check actual usage during generation via `kubectl -n lms top pod -l app=llm-endpoint` when metrics are available. A single-replica restart briefly interrupts AI calls while the LMS continues serving other requests.

## Verification and troubleshooting

```bash
# From llm-endpoint/ with Python 3.12
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v

# From the repository root
docker compose --profile ai config --quiet
kubectl -n lms logs deployment/llm-endpoint
kubectl -n lms describe deployment llm-endpoint
```

CI tests use a mocked Gemini transport and need no key. If readiness fails, check the Secret reference and local settings without printing Secret contents. If readiness succeeds and generation returns 503, verify key validity, eligible region, model access, and provider connectivity. A 429 can come from Django, the gateway, or Google's project quota. When debugging a rollout, check pod events for image pull or scheduling failures.
