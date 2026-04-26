/**
 * Gemini Vision service — sends a food photo to Gemini and returns
 * structured macro data.
 *
 * Requires EXPO_PUBLIC_GEMINI_API_KEY to be set (EAS secret or .env).
 */
import { GoogleGenerativeAI, Part } from "@google/generative-ai";

const API_KEY = process.env.EXPO_PUBLIC_GEMINI_API_KEY ?? "";

export interface ParsedMacros {
  food_name: string;
  meal_type: string;
  serving_amount: number;
  serving_unit: string;
  calories: number;
  protein_g: number;
  carbs_g: number;
  fat_g: number;
  fiber_g: number;
  sodium_mg: number;
  confidence_note?: string;
}

const PROMPT = `
You are a nutrition analysis assistant.
Look at this food photo and estimate the nutritional content.
Respond ONLY with a single valid JSON object — no markdown, no explanation.

Required fields:
{
  "food_name": "descriptive name of the food",
  "meal_type": "breakfast|lunch|dinner|snack|anytime",
  "serving_amount": <number>,
  "serving_unit": "grams|oz|cup|serving|piece|...",
  "calories": <number>,
  "protein_g": <number>,
  "carbs_g": <number>,
  "fat_g": <number>,
  "fiber_g": <number>,
  "sodium_mg": <number>,
  "confidence_note": "optional note about estimation confidence"
}

Be as accurate as possible based on typical portion sizes. If uncertain, lean toward average restaurant/home values.
`.trim();

/**
 * Analyse a food photo using Gemini Vision.
 * @param base64Image  Base64-encoded JPEG/PNG image string (no data URI prefix).
 * @param mimeType     e.g. "image/jpeg"
 */
export async function analyzeFood(
  base64Image: string,
  mimeType: "image/jpeg" | "image/png" = "image/jpeg"
): Promise<ParsedMacros> {
  if (!API_KEY) throw new Error("EXPO_PUBLIC_GEMINI_API_KEY is not set");

  const genAI = new GoogleGenerativeAI(API_KEY);
  const model = genAI.getGenerativeModel({ model: "gemini-1.5-flash" });

  const imagePart: Part = {
    inlineData: { data: base64Image, mimeType },
  };

  const result = await model.generateContent([PROMPT, imagePart]);
  const text = result.response.text().trim();

  // Strip accidental markdown code fences
  const cleaned = text.replace(/^```(?:json)?/i, "").replace(/```$/, "").trim();

  try {
    return JSON.parse(cleaned) as ParsedMacros;
  } catch {
    throw new Error(`Gemini returned non-JSON: ${text.slice(0, 200)}`);
  }
}
