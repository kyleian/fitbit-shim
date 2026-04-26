/**
 * API service — talks to the fitbit-shim FastAPI backend.
 * BASE_URL is read from the environment or defaults to localhost for dev.
 * In production builds set EXPO_PUBLIC_API_URL in your EAS secrets.
 */
import Constants from "expo-constants";

const BASE_URL: string =
  (Constants.expoConfig?.extra?.apiUrl as string | undefined) ??
  process.env.EXPO_PUBLIC_API_URL ??
  "http://10.0.2.2:8000"; // Android emulator → host machine localhost

async function request<T>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const res = await fetch(`${BASE_URL}${path}`, {
    headers: { "Content-Type": "application/json", ...options.headers },
    ...options,
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`API ${res.status}: ${text}`);
  }
  return res.json() as Promise<T>;
}

// ── Auth ────────────────────────────────────────────────────────────────────

/** Returns the URL to open in a browser to start the Fitbit OAuth flow. */
export function getFitbitLoginUrl(): string {
  return `${BASE_URL}/auth/fitbit/login?source=mobile`;
}

// ── Food logs ───────────────────────────────────────────────────────────────

export interface FoodLogPayload {
  log_date: string;       // YYYY-MM-DD
  meal_type?: string;
  food_name: string;
  serving_amount?: number;
  serving_unit?: string;
  calories?: number;
  carbs_g?: number;
  fat_g?: number;
  protein_g?: number;
  fiber_g?: number;
  sodium_mg?: number;
  source?: string;
  extra?: Record<string, unknown>;
}

export interface FoodLog {
  id: string;
  log_date: string;
  meal_type: string | null;
  food_name: string;
  calories: number | null;
  carbs_g: number | null;
  fat_g: number | null;
  protein_g: number | null;
  source: string | null;
}

export interface CreateFoodLogResponse {
  food_log_id: string;
  upload_job_id: string;
}

export function createFoodLog(
  userId: string,
  payload: FoodLogPayload
): Promise<CreateFoodLogResponse> {
  return request(`/users/${userId}/food-logs`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function listFoodLogs(userId: string): Promise<FoodLog[]> {
  return request(`/users/${userId}/food-logs`);
}

// ── Upload jobs ──────────────────────────────────────────────────────────────

export interface UploadJob {
  id: string;
  food_log_id: string;
  status: "pending" | "running" | "success" | "failed" | "dead";
  retry_count: number;
  fitbit_log_id: string | null;
  last_error: string | null;
}

export function listJobs(userId: string): Promise<UploadJob[]> {
  return request(`/users/${userId}/upload-jobs`);
}

export function retryJob(userId: string, jobId: string): Promise<UploadJob> {
  return request(`/users/${userId}/upload-jobs/${jobId}/retry`, {
    method: "POST",
  });
}
