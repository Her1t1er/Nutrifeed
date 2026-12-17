# NutriFeed – Backend API

FastAPI backend that connects the NutriFeed web app to **MobileNetV2 food recognition**, a **human-in-the-loop
confirmation step**, **nutrition estimation**, **meal classification**, **recommendations in English and
Kinyarwanda**, and a **consent-based continuous-learning pipeline**.

> All nutrition results are *estimates* for general guidance. They are not a medical diagnosis and do not
> describe a child's overall nutritional status.

---

## 1. Quick start (development)

Requirements: Python 3.11+ and PostgreSQL 14+. TensorFlow is **not** needed to run the API or its tests.

```bash
cd backend
python -m venv .venv
.venv/Scripts/activate            # Windows   (Linux/macOS: source .venv/bin/activate)
pip install -r requirements-dev.txt

cp .env.example .env              # set DATABASE_URL and SECRET_KEY
createdb nutrifeed                # or create the database any other way

alembic upgrade head              # create the schema
python -m scripts.seed            # food catalogue, composition data, nutrition categories (idempotent)
python -m scripts.create_admin --email admin@example.org --name "Platform Admin"

uvicorn app.main:app --reload     # http://localhost:8000/docs  (Swagger UI)
```

Run the tests (in-memory SQLite, temporary storage, no model needed):

```bash
pytest
```

Production-like stack (PostgreSQL + Redis + API + Celery worker + scheduler): `docker compose up --build`.
Build with `--build-arg INSTALL_ML=1` to include TensorFlow for serving a trained model.

---

## 2. Architecture

```
app/
  main.py              app factory: routers, CORS, security headers, error handlers, model warm-up
  core/                config (env vars), security (Argon2id, JWT), permissions, dependencies, errors, rate limit
  database/            declarative base (portable UUID/JSON types), engine + sessions
  models/              SQLAlchemy models (28 tables)
  schemas/             Pydantic request/response models
  api/routes/          thin HTTP layer, one module per area; api/presenters.py builds responses
  services/            business logic, one service per responsibility (see below)
  ai/                  preprocessing, model config, loader, recognizers, model registry, class_labels.json
  content/             nutrition_rules.json + templates.json (reviewable rules and EN/RW texts)
  seed_data/           catalogue.json (initial foods + composition)
  workers/             Celery app and background tasks (dataset build, training packages, retention)
  utils/               storage backends, image validation, perceptual hashing, e-mail
migrations/            Alembic
training/              MobileNetV2 training script for Google Colab / GPU hosts
scripts/               seed, create_admin
tests/                 pytest suite (kept outside app/ so it is not shipped in the image)
```

| Service | Responsibility |
|---|---|
| `auth_service` | registration, login, refresh-token rotation, logout, password reset/change, deactivation |
| `child_service` | child profiles, explicit access grants for teachers / CHWs |
| `food_service` | food catalogue (central label source), composition data, admin management |
| `image_service` | photo storage, signed short-lived image URLs |
| `meal_service` | meal creation from upload, history/filtering, photo replacement, deletion |
| `recognition_service` | runs the active model, stores top-3 suggestions (never used for nutrition) |
| `confirmation_service` | user confirmation of one or more foods from the full catalogue |
| `nutrition_service` | portions and the calculation engine |
| `classification_service` | rule-based Balanced / Needs improvement / Nutritionally limited |
| `recommendation_service` | practical suggestions, rendered in EN or RW |
| `analysis_service` | orchestrates nutrition → classification → recommendations |
| `reporting_service` | child reports, trends, user and admin summaries |
| `consent_service` | explicit training consent, withdrawal, deletion and traceability |
| `dataset_service` | validation, de-duplication, leakage-free splits, dataset versions |
| `model_service` | model registration, evaluation gates, deployment, rollback, training jobs |

The AI recognition, confirmation, nutrition and recommendation steps are independent: nutrition only ever
reads **confirmed** foods and **user-entered** portions; classification and recommendations only read the
calculated facts. AI confidence is never an input to them.

---

## 3. Meal analysis workflow (API)

All endpoints are under `/api/v1`. Authenticated requests send `Authorization: Bearer <access_token>`.

| Step | Call | Result |
|---|---|---|
| 1 | `POST /auth/login` | access token (15 min) + refresh token (rotated, 14 days) |
| 2–3 | `POST /meals/analyze` (multipart: `image`, `child_id`, `meal_type`, optional `meal_date`) | meal in `awaiting_confirmation`, top-3 suggestions with confidence, `notices`, signed `image_url` |
| 4 | `GET /foods` then `POST /meals/{id}/confirm` `{"confirmed_foods":[{"food_id":…}, …], "unsupported_foods":[{"name":"…"}]}` | `awaiting_portions`; corrections later via `PUT /meals/{id}/confirmed-foods` |
| 5 | `POST /meals/{id}/portions` `{"portions":[{"food_id":…,"quantity":150,"unit":"g"}]}` | units: `g`, `ml` (needs a density), `serving`, `household` (needs a defined measure) |
| 6–8 | `POST /meals/{id}/nutrition/calculate` | totals, per-food contributions, limitations, classification and recommendations (`completed`) |
| 9 | `GET /meals`, `GET /meals/{id}` | history and full record (filters: `child_id`, `date_from`, `date_to`, `status`) |
| 10 | `GET /consent/text`, `POST /meals/{id}/consent` `{"granted":true,"guardian_attestation":true}` | optional contribution to future training |

Meal states: `uploaded → processing → awaiting_confirmation → awaiting_portions → completed`, or `failed` if
recognition fails (the user can still select foods manually). If some portions are missing, a partial
result is returned with `is_complete: false` and the missing foods listed; nothing is guessed.

Language: responses use the user's `preferred_language`; override with `?lang=en` or `?lang=rw`.

Errors always look like `{"error": {"code": "MEAL_NOT_FOUND", "message": "…", "details": …}}` with a
matching HTTP status (401 invalid/expired token, 403 forbidden, 404 not found, 409 wrong state,
413/415/422 invalid uploads or input, 429 rate limited, 503 model or database unavailable). Stack traces are
never returned.

The complete, interactive reference is at `/docs` (disabled when `ENVIRONMENT=production`).

---

## 4. AI food recognition

* `app/ai/preprocessing.py` is the **single** preprocessing implementation: EXIF orientation → RGB →
  bilinear resize to 224×224 → `x / 127.5 − 1` (identical to `mobilenet_v2.preprocess_input`). The training
  script imports the same module, so training and inference cannot drift apart.
* `ModelRegistry` loads the **active** model once and caches it; every worker process notices deployments
  and rollbacks by comparing the active version id.
* The `Recognizer` interface hides the model type. `single_label` (softmax) models return ranked
  alternatives and the API tells the user to select every food on mixed plates; `multi_label` (sigmoid)
  models also return all foods above their threshold. A detection model can be added as another
  `Recognizer` without touching the API, confirmation or nutrition code.
* Every model's class labels must exist in the food catalogue. This is checked at registration and deployment.
* No model deployed:
  * development (`AI_ALLOW_MOCK=true`): a deterministic **mock** answers, flagged `is_mock: true` with a
    `DEVELOPMENT MOCK` notice;
  * production (mock disabled, enforced at start-up): `recognition_status: "unavailable"` and the user picks
    foods from the catalogue.

### Model lifecycle

```
consented photos ─► POST /admin/dataset/prepare ─► dataset version (train/validation/test)
                 ─► POST /admin/training-jobs    ─► job_spec.json + consent-filtered manifest.csv
                 ─► train in Colab: training/train_mobilenetv2.py
                 ─► copy <version>/ (model.keras, model_config.json) into MODEL_DIR
                 ─► POST /admin/models {"artifact_path": "<version>"}
                 ─► POST /admin/models/{id}/evaluation  (test-set metrics from evaluation.json)
                 ─► POST /admin/models/{id}/deploy      (only if approved and loadable)
                 ─► POST /admin/models/{id}/rollback    (re-activate a previous version)
```

Deployment criteria (env vars): top-1 accuracy ≥ 0.50, top-3 accuracy not required (threshold 0), and top-1
not worse than the active model's.

Browser models (TensorFlow.js): put `model.json` + weight shards in the frontend's `public/models/<version>/`
(the app downloads and runs them on the device), and the same files plus a `model_config.json` with
`"runtime": "browser"` in `MODEL_DIR/<version>/` to register them. Then:
`python -m scripts.deploy_model <version> --top1 <accuracy>`. Previous versions are kept with status `retired` for rollback. The model is never trained
inside an API request, and never automatically after uploads.

Training (Colab, TensorFlow 2.16+):

```bash
python training/train_mobilenetv2.py --data-dir <dataset export or class folders> \
       --output out --version mobilenetv2-2027.01.0 [--multi-label]
```

To **serve** a real model, the API needs TensorFlow: `pip install -r requirements-ml.txt` on a Python
version TensorFlow supports (3.10–3.12 at the time of writing).

---

## 5. Consent and continuous learning

* Consent is asked **per photo**, is separate from using the app, and is recorded with a versioned consent
  text. Only the adult who registered the child can grant it, with an explicit guardian attestation.
  Teachers/CHWs cannot consent on a child's behalf.
* **Granted:** the photo is copied to a separate `training-consented/` area with a snapshot of the confirmed
  labels, the model version that made the predictions, and status `pending_review`.
* **Declined:** nothing is copied; the meal analysis is unaffected.
* **Withdrawn** (`DELETE /meals/{id}/consent`, also implied by deleting the meal or its photo): the training
  copy and all dataset-export copies are deleted, the example is excluded from every future training
  manifest, and a `consent_withdrawals` record lists the affected dataset versions and models.
  `retraining_review_required` is set when a retained model was trained on it. Procedure: review flagged
  withdrawals, retrain from a new dataset version (which automatically excludes the image), evaluate,
  deploy, and retire the affected model.
* **Dataset validation:** readability, integrity hash, minimum size, brightness, sharpness, labels in the
  catalogue, incomplete labels (plate contained unsupported foods), exact duplicates, and conflicting labels
  between near-duplicates.
* **No leakage:** near-duplicates (perceptual hash) are grouped, and each group is assigned to one split by a
  stable hash, so duplicates never cross train/validation/test, even across dataset versions.

---

## 6. Security and privacy

* Argon2id password hashing; short-lived JWT access tokens; opaque refresh tokens stored as SHA-256 hashes,
  rotated on use, with **reuse detection** (reusing an old token revokes all sessions). Password
  change/reset and "log out everywhere" also invalidate outstanding access tokens.
* Password reset never reveals whether an e-mail is registered and never returns the token.
* Role-based access: parents own their children. Teachers/CHWs see only children explicitly shared with
  them (`view` or `manage`). Administrators manage the platform but do **not** get implicit access to
  children's profiles or photos; they see aggregated statistics only. Unauthorized resources return 404 so
  IDs cannot be probed.
* Uploads: JPEG/PNG only, size limit, magic-byte and content checks, decompression-bomb guard, full decode.
  Images are **re-encoded, which strips EXIF metadata such as GPS location**.
* Photos live in private object storage (local directory or S3) under random keys. They are served only
  through authorized endpoints or 10-minute signed URLs bound to one meal, with `Cache-Control: no-store`.
* CORS restricted to `CORS_ORIGINS`; security headers; rate limits on auth and upload endpoints (in-process:
  use a shared limiter at the proxy when running several hosts).
* Audit log for admin actions, catalogue changes, model deployments/rollbacks, consent decisions, deletions
  and every admin view of a training photo (`GET /admin/audit-logs`).
* Retention: `MEAL_IMAGE_RETENTION_DAYS` deletes old meal photos daily (Celery beat) while keeping the
  nutrition records. Permanent child deletion (`DELETE /children/{id}?permanent=true`) removes all meals
  and photos.

---

## 7. Data that must be reviewed before real-world use

| Item | Where | Status |
|---|---|---|
| Food composition values (per 100 g) and standard serving sizes | `app/seed_data/catalogue.json` | Converted from the frontend's approximate placeholders. The data source is marked **unverified**, and every result says so. Replace via `POST /admin/foods/{id}/nutrition` with a verified Rwandan/East African food composition table. |
| Daily reference values and classification thresholds | `app/content/nutrition_rules.json` | Draft carried over from the frontend; needs nutritionist review. |
| Kinyarwanda texts | `app/content/templates.json`, consent text in `consent_service.py` | Recommendation and category texts come from the frontend; the rest are new drafts. All need native-speaker review. |
| Household measures | `household_measures` table | Empty on purpose: add only conversions with a documented source. |
| Consent wording | `consent_service.CONSENT_TEXT` | Needs legal/ethics review (e.g. Rwanda's data protection law, research ethics approval). |

---

## 8. Connecting the frontend

The React frontend in the repository root is wired to this API (see `../docs/API_CONTRACT.md`).

```bash
# terminal 1: backend
cd backend && uvicorn app.main:app --reload            # http://localhost:8000
# terminal 2: frontend
echo "VITE_API_BASE_URL=http://localhost:8000/api/v1" > ../.env.local
cd .. && npm run dev                                   # http://localhost:5173
```

`CORS_ORIGINS` must include the frontend's address (the default is `http://localhost:5173`). If
`VITE_API_BASE_URL` is empty, the frontend stays in demonstration mode and makes no calls to this backend.
