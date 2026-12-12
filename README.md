# NutriFeed – Frontend

AI-powered food recognition and child nutrition guidance using local Rwandan foods.
This repository contains the **frontend only** (React + TypeScript + Vite). The AI model and backend are separate.

## Run it

```bash
npm install
npm run dev        # http://localhost:5173
npm run build      # production build in dist/
```

## Demonstration mode vs. real backend

| `VITE_API_BASE_URL` | Behaviour |
|---|---|
| empty (default) | **Demonstration mode.** Data is stored in the browser (localStorage) and seeded with sample children/meals. "Analyze Meal" returns one of a few fixed sample results. Every screen says clearly that this is demo data, not a real AI analysis. |
| set, e.g. `http://localhost:8000/api` | All calls go to the backend described in [docs/API_CONTRACT.md](docs/API_CONTRACT.md). |

Copy `.env.example` to `.env` to configure. In demo mode, any valid Rwandan phone number (e.g. `0788123456`) or email, plus a password of 6+ characters, logs in.

## Main user journey

Login → Dashboard → Analyze meal (choose child → add photo → analyze) → Results (recognised foods, nutrition, meal rating, recommendations; foods can be corrected) → Save → Meal history / Reports.

## Project structure

```
src/
  api/          config, fetch wrapper, services (the only place that talks to data)
  context/      auth, data (children + meals + unsaved draft), toasts
  i18n/         en.ts (source of truth), rw.ts (typed against en), provider
  data/         food reference values, sample data
  utils/        nutrition estimation rules, age, validation, image handling
  components/
    ui/         design-system primitives (Button, Card, Field, Modal, Badges, Meter…)
    layout/     app shell (sidebar, mobile drawer + bottom nav), route guard
    food/       SVG food illustrations and meal plate
    charts/     dependency-free SVG charts
    results/    the analysis results view
  pages/        Landing, Login/Register, Dashboard, Analyze, Results, Children, History, Reports
  styles/       tokens.css (colours, type, spacing) + component/layout/page CSS
```

## Before real-world use

- **Nutrient values and targets** in `src/data/foods.ts` and `src/utils/nutrition.ts` are approximate placeholders. They need review by a nutritionist and should come from Rwandan food composition data (ideally from the backend).
- **Kinyarwanda translations** in `src/i18n/rw.ts` are drafts. A native speaker, ideally one who knows health terms, should review them.
- Contact details in the footer are placeholders.
