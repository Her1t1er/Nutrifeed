/**
 * When VITE_API_BASE_URL is not set the app runs in DEMONSTRATION mode:
 * data is stored in the browser and meal "analysis" returns labelled sample results.
 */
export const API_BASE_URL: string = (import.meta.env.VITE_API_BASE_URL ?? '').replace(/\/$/, '');
export const IS_DEMO_MODE = API_BASE_URL === '';
