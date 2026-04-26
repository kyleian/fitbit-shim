/**
 * Tests for user storage (AsyncStorage wrapper).
 */
import { saveUser, loadUser, clearUser } from "@/store/user";

// Mock AsyncStorage
jest.mock("@react-native-async-storage/async-storage", () => ({
  multiSet: jest.fn(),
  multiGet: jest.fn(),
  multiRemove: jest.fn(),
}));

const AsyncStorage = require("@react-native-async-storage/async-storage");

beforeEach(() => jest.clearAllMocks());

describe("saveUser", () => {
  it("calls multiSet with user_id and display_name", async () => {
    AsyncStorage.multiSet.mockResolvedValueOnce(undefined);
    await saveUser("user-123", "Kyle");

    expect(AsyncStorage.multiSet).toHaveBeenCalledWith([
      ["fitbitshim_user_id", "user-123"],
      ["fitbitshim_display_name", "Kyle"],
    ]);
  });
});

describe("loadUser", () => {
  it("returns user data when stored", async () => {
    AsyncStorage.multiGet.mockResolvedValueOnce([
      ["fitbitshim_user_id", "user-123"],
      ["fitbitshim_display_name", "Kyle"],
    ]);

    const result = await loadUser();
    expect(result).toEqual({ userId: "user-123", displayName: "Kyle" });
  });

  it("returns null when no user stored", async () => {
    AsyncStorage.multiGet.mockResolvedValueOnce([
      ["fitbitshim_user_id", null],
      ["fitbitshim_display_name", null],
    ]);

    const result = await loadUser();
    expect(result).toBeNull();
  });

  it("falls back to empty string for missing display name", async () => {
    AsyncStorage.multiGet.mockResolvedValueOnce([
      ["fitbitshim_user_id", "user-456"],
      ["fitbitshim_display_name", null],
    ]);

    const result = await loadUser();
    expect(result).toEqual({ userId: "user-456", displayName: "" });
  });
});

describe("clearUser", () => {
  it("calls multiRemove with both keys", async () => {
    AsyncStorage.multiRemove.mockResolvedValueOnce(undefined);
    await clearUser();

    expect(AsyncStorage.multiRemove).toHaveBeenCalledWith([
      "fitbitshim_user_id",
      "fitbitshim_display_name",
    ]);
  });
});
