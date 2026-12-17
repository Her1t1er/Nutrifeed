# How the frontend uses the backend API

The frontend talks to the NutriFeed backend in `backend/` (full reference: `backend/README.md` and the
OpenAPI docs at `http://localhost:8000/docs`). All calls go through `src/api/services.ts`; the backend's
JSON is converted to the frontend's types in `src/api/backend.ts`.

* **Base URL:** `VITE_API_BASE_URL`, e.g. `http://localhost:8000/api/v1`. If it is empty, the app runs in
  demonstration mode and makes no network calls.
* **Auth:** `Authorization: Bearer <access_token>`. When a call gets a 401, the client exchanges the refresh
  token once (`POST /auth/refresh`) and retries. If that fails, the user is signed out.
* **Errors:** `{"error": {"code", "message", "details"}}`. The client reads it into `ApiError(message, status, code)`.

## Auth
| Frontend | Backend |
|---|---|
| login `{contact, password}` | `POST /auth/login {email, password}` → `{access_token, refresh_token, user}` |
| register `{name, contact, role, password}` | `POST /auth/register {full_name, email, password, role, preferred_language}` |
| logout | `POST /auth/logout {refresh_token}` (best effort), then local tokens are cleared |
| language switch | `PATCH /users/me {preferred_language}` |

In API mode, sign-in uses email only, and new passwords need at least 8 characters, as the server requires.

## Children
`GET/POST /children`, `PUT /children/{id}`, `DELETE /children/{id}?permanent=true` (also deletes the
child's meals and photos). Field mapping: `display_name ↔ name` and `date_of_birth ↔ birthDate`.
`is_owner ↔ isOwner` decides who may answer the photo-consent question. Lists are paginated, and the client
reads every page.

## Meal analysis: the human confirms, the server calculates
0. On-device recognition. `GET /ai/model` returns the active model. When its `runtime` is `browser`, the app
   loads `model_url` (a TensorFlow.js model in `public/models/<version>/`, cached offline by the service
   worker) and runs the photo through it. See `src/ai/foodRecognition.ts`.
1. `POST /meals/analyze` (multipart `image`, `child_id`, `meal_type`, `meal_date`, and optionally
   `client_predictions` = `{"model_version", "scores": [one per class label]}` from step 0). The server checks
   the scores against the active model. If they are missing or stale, or the model could not run, the meal
   is still saved and the user picks the foods from the list. The meal is now saved on the server, and the
   app opens `/app/meals/{id}`.
2. The confirmation screen (`ConfirmFoods`) shows the AI `predictions` as suggestions only, plus the full
   `GET /foods` catalogue. The user chooses the foods, can add foods that are not in the catalogue
   (recorded, but not counted), and must enter an amount for each food (servings, g or ml). Amounts are never
   pre-filled.
3. `POST /meals/{id}/confirm` (or `PUT /meals/{id}/confirmed-foods` when correcting), then
   `POST /meals/{id}/portions`, then `POST /meals/{id}/nutrition/calculate?lang=en|rw`.
4. The results screen comes from `MealDetailOut`:
   * nutrients the server could not calculate (`null`) are shown as "Not available", never as 0;
   * the server's category, explanation, strengths, gaps and limitations are shown in the requested language;
   * recommendations are shown by `key`.

No nutrition is calculated in the browser in API mode.

## Meals list
`GET /meals` (paginated). Completed meals become `MealAnalysis` records for the dashboard, history and reports
(using `foods`, `totals`, `category`, `child_age_months` and `image_url` from the summary). Meals that are not
confirmed yet appear under "Meals waiting for your confirmation" on the Analyze page. `DELETE /meals/{id}`
removes a meal.

## Photos and consent
* `image_url` is a short-lived signed path on the API host (10 minutes by default). When it has expired, the
  thumbnail falls back to the illustrated plate.
* On completed meals, the child's owner sees an optional consent card. It uses `GET /consent/text`,
  `POST /meals/{id}/consent {granted, guardian_attestation}` to allow or decline, and
  `DELETE /meals/{id}/consent` to withdraw.
