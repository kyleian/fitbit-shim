/**
 * Tests for the fitbit-shim API client.
 * fetch is mocked — no network required.
 */

// Mock expo-constants before importing api
jest.mock("expo-constants", () => ({
  expoConfig: { extra: { apiUrl: "http://localhost:8000" } },
}));

import {
  getFitbitLoginUrl,
  createFoodLog,
  listFoodLogs,
  retryJob,
  type FoodLogPayload,
} from "@/services/api";

const mockFetch = jest.fn();
global.fetch = mockFetch;

function mockOk(body: unknown) {
  mockFetch.mockResolvedValueOnce({
    ok: true,
    json: async () => body,
  });
}

function mockError(status: number, text: string) {
  mockFetch.mockResolvedValueOnce({
    ok: false,
    status,
    text: async () => text,
  });
}

beforeEach(() => jest.clearAllMocks());

describe("getFitbitLoginUrl", () => {
  it("returns the login URL with ?source=mobile", () => {
    const url = getFitbitLoginUrl();
    expect(url).toContain("/auth/fitbit/login?source=mobile");
  });
});

describe("createFoodLog", () => {
  it("POSTs to the correct endpoint and returns food_log_id", async () => {
    mockOk({ food_log_id: "log-123", upload_job_id: "job-456" });

    const payload: FoodLogPayload = {
      log_date: "2026-04-26",
      food_name: "Chicken",
      calories: 300,
      meal_type: "lunch",
    };
    const result = await createFoodLog("user-1", payload);

    expect(result.food_log_id).toBe("log-123");
    expect(result.upload_job_id).toBe("job-456");

    expect(mockFetch).toHaveBeenCalledWith(
      "http://localhost:8000/users/user-1/food-logs",
      expect.objectContaining({ method: "POST" })
    );
  });

  it("throws on non-2xx response", async () => {
    mockError(422, "Validation error");
    await expect(createFoodLog("user-1", { log_date: "2026-01-01", food_name: "x" })).rejects.toThrow(
      "422"
    );
  });
});

describe("listFoodLogs", () => {
  it("GETs food logs for a user", async () => {
    const logs = [{ id: "log-1", food_name: "Apple", log_date: "2026-04-26", calories: 80 }];
    mockOk(logs);

    const result = await listFoodLogs("user-1");
    expect(result).toHaveLength(1);
    expect(result[0].food_name).toBe("Apple");
  });
});

describe("retryJob", () => {
  it("POSTs to the retry endpoint", async () => {
    mockOk({ id: "job-1", status: "pending", retry_count: 0, food_log_id: "log-1", fitbit_log_id: null, last_error: null });

    const result = await retryJob("user-1", "job-1");
    expect(result.status).toBe("pending");
    expect(mockFetch).toHaveBeenCalledWith(
      "http://localhost:8000/users/user-1/upload-jobs/job-1/retry",
      expect.objectContaining({ method: "POST" })
    );
  });
});
