# Backend API contract (expected by the frontend)

Base URL comes from `VITE_API_BASE_URL`. JSON everywhere except the image upload. Authenticated requests send `Authorization: Bearer <token>`.
Errors: non-2xx with optional body `{ "message": string }`. Types referenced below live in `src/types/index.ts`.

## Auth
| Method | Path | Body | Response |
|---|---|---|---|
| POST | `/auth/login` | `{ contact, password }` | `{ token, user: User }` |
| POST | `/auth/register` | `{ name, contact, role: 'parent'\|'teacher'\|'chw', password }` | `{ token, user: User }` |

## Children
| Method | Path | Body | Response |
|---|---|---|---|
| GET | `/children` | – | `Child[]` |
| POST | `/children` | `{ name, birthDate: 'YYYY-MM-DD', gender?, notes? }` | `Child` |
| PUT | `/children/:id` | same as POST | `Child` |
| DELETE | `/children/:id` | – | 204 (also deletes the child's meals) |

## Meal analysis (AI model)
`POST /meals/analyze` with `multipart/form-data`:
- `image` (JPEG/PNG/WEBP, ≤ 10 MB)
- `childId`, `childAgeMonths`, `mealType` (`breakfast|lunch|dinner|snack`)

Response:
```json
{
  "foods": [{ "key": "ubugari", "confidence": 0.93, "servings": 1.0 }],
  "imageUrl": "https://…/optional-stored-image.jpg",
  "totals": { "kcal": 0, "protein": 0, "carbs": 0, "fat": 0, "fiber": 0, "iron": 0, "vitaminA": 0, "vitaminC": 0, "calcium": 0, "zinc": 0 },
  "category": "balanced | needs_improvement | limited",
  "recommendations": [{ "key": "addProtein", "priority": "high" }]
}
```
`foods[].key` must be one of the `FoodKey` values. `totals`, `category` and `recommendations` are optional. If any is missing, the frontend works it out from `foods` using `src/utils/nutrition.ts`. An empty `foods` array is shown as "no food recognised". The response is **not** saved until the user presses *Save*.

## Meals
| Method | Path | Body | Response |
|---|---|---|---|
| GET | `/meals` | – | `MealAnalysis[]` (newest first) |
| GET | `/meals/:id` | – | `MealAnalysis` |
| POST | `/meals` | `AnalysisDraft` (the user may have corrected the foods) | `MealAnalysis` |
| DELETE | `/meals/:id` | – | 204 |
