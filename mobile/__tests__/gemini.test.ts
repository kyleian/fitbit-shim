/**
 * Tests for the Gemini Vision macro parser.
 * The Google AI SDK is mocked — no API key or network needed.
 */
import { analyzeFood, type ParsedMacros } from "@/services/gemini";

// Mock the entire @google/generative-ai package
jest.mock("@google/generative-ai", () => {
  return {
    GoogleGenerativeAI: jest.fn().mockImplementation(() => ({
      getGenerativeModel: jest.fn().mockReturnValue({
        generateContent: jest.fn(),
      }),
    })),
  };
});

const { GoogleGenerativeAI } = require("@google/generative-ai");

function setGeminiResponse(text: string) {
  const mockGenerate = GoogleGenerativeAI.mock.results[0]?.value
    .getGenerativeModel()
    .generateContent;
  if (mockGenerate) {
    mockGenerate.mockResolvedValueOnce({ response: { text: () => text } });
  }
}

const VALID_RESPONSE: ParsedMacros = {
  food_name: "Grilled Salmon",
  meal_type: "dinner",
  serving_amount: 1,
  serving_unit: "fillet",
  calories: 412,
  protein_g: 45,
  carbs_g: 0,
  fat_g: 24,
  fiber_g: 0,
  sodium_mg: 310,
  confidence_note: "Typical 6oz salmon fillet",
};

beforeEach(() => {
  jest.clearAllMocks();
  // Re-mock after clearAllMocks
  GoogleGenerativeAI.mockImplementation(() => ({
    getGenerativeModel: jest.fn().mockReturnValue({
      generateContent: jest.fn().mockResolvedValue({
        response: { text: () => JSON.stringify(VALID_RESPONSE) },
      }),
    }),
  }));
  process.env.EXPO_PUBLIC_GEMINI_API_KEY = "test-key";
});

describe("analyzeFood", () => {
  it("parses a valid JSON response from Gemini", async () => {
    const result = await analyzeFood("base64encodedimage==", "image/jpeg");

    expect(result.food_name).toBe("Grilled Salmon");
    expect(result.calories).toBe(412);
    expect(result.protein_g).toBe(45);
    expect(result.meal_type).toBe("dinner");
  });

  it("strips markdown code fences from Gemini output", async () => {
    const withFences = `\`\`\`json\n${JSON.stringify(VALID_RESPONSE)}\n\`\`\``;
    GoogleGenerativeAI.mockImplementationOnce(() => ({
      getGenerativeModel: jest.fn().mockReturnValue({
        generateContent: jest.fn().mockResolvedValue({
          response: { text: () => withFences },
        }),
      }),
    }));

    const result = await analyzeFood("base64==", "image/png");
    expect(result.food_name).toBe("Grilled Salmon");
  });

  it("throws if Gemini returns non-JSON", async () => {
    GoogleGenerativeAI.mockImplementationOnce(() => ({
      getGenerativeModel: jest.fn().mockReturnValue({
        generateContent: jest.fn().mockResolvedValue({
          response: { text: () => "I cannot determine the calories from this image." },
        }),
      }),
    }));

    await expect(analyzeFood("base64==", "image/jpeg")).rejects.toThrow(
      "Gemini returned non-JSON"
    );
  });

  it("throws if EXPO_PUBLIC_GEMINI_API_KEY is not set", async () => {
    delete process.env.EXPO_PUBLIC_GEMINI_API_KEY;
    await expect(analyzeFood("base64==", "image/jpeg")).rejects.toThrow(
      "EXPO_PUBLIC_GEMINI_API_KEY is not set"
    );
  });
});
