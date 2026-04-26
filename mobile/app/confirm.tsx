/**
 * Confirm screen — shown after Gemini analysis.
 * User can edit any field before saving + uploading.
 *
 * Params: { macros: JSON string, userId: string }
 */
import { useState } from "react";
import {
  View,
  Text,
  TextInput,
  StyleSheet,
  ScrollView,
  TouchableOpacity,
  Alert,
  ActivityIndicator,
} from "react-native";
import { useLocalSearchParams, useRouter } from "expo-router";
import type { ParsedMacros } from "@/services/gemini";
import { createFoodLog } from "@/services/api";
import { colors, spacing, radius, font } from "@/theme";

type MacroKey = keyof ParsedMacros;

interface Field {
  label: string;
  key: MacroKey;
  unit?: string;
  numeric?: boolean;
  options?: string[];
}

const FIELDS: Field[] = [
  { label: "Food name", key: "food_name" },
  { label: "Meal type", key: "meal_type", options: ["breakfast", "lunch", "dinner", "snack", "anytime"] },
  { label: "Serving amount", key: "serving_amount", numeric: true },
  { label: "Serving unit", key: "serving_unit" },
  { label: "Calories", key: "calories", unit: "kcal", numeric: true },
  { label: "Protein", key: "protein_g", unit: "g", numeric: true },
  { label: "Carbs", key: "carbs_g", unit: "g", numeric: true },
  { label: "Fat", key: "fat_g", unit: "g", numeric: true },
  { label: "Fiber", key: "fiber_g", unit: "g", numeric: true },
  { label: "Sodium", key: "sodium_mg", unit: "mg", numeric: true },
];

export default function ConfirmScreen() {
  const { macros: macrosJson, userId } = useLocalSearchParams<{ macros: string; userId: string }>();
  const router = useRouter();
  const initial = JSON.parse(macrosJson ?? "{}") as ParsedMacros;
  const [form, setForm] = useState<ParsedMacros>(initial);
  const [saving, setSaving] = useState(false);

  function update(key: MacroKey, value: string) {
    setForm((prev) => ({
      ...prev,
      [key]: FIELDS.find((f) => f.key === key)?.numeric ? parseFloat(value) || 0 : value,
    }));
  }

  async function save() {
    if (!userId) { Alert.alert("Error", "Not authenticated"); return; }
    setSaving(true);
    try {
      const today = new Date().toISOString().slice(0, 10);
      await createFoodLog(userId, {
        log_date: today,
        meal_type: form.meal_type,
        food_name: form.food_name,
        serving_amount: form.serving_amount,
        serving_unit: form.serving_unit,
        calories: form.calories,
        protein_g: form.protein_g,
        carbs_g: form.carbs_g,
        fat_g: form.fat_g,
        fiber_g: form.fiber_g,
        sodium_mg: form.sodium_mg,
        source: "gemini",
        extra: form.confidence_note ? { confidence_note: form.confidence_note } : undefined,
      });
      router.replace("/(tabs)/history");
    } catch (err: unknown) {
      Alert.alert("Save failed", err instanceof Error ? err.message : String(err));
    } finally {
      setSaving(false);
    }
  }

  return (
    <ScrollView style={styles.container} contentContainerStyle={styles.content} keyboardShouldPersistTaps="handled">
      {initial.confidence_note && (
        <View style={styles.note}>
          <Text style={styles.noteText}>💡 {initial.confidence_note}</Text>
        </View>
      )}

      {FIELDS.map(({ label, key, unit, numeric, options }) =>
        options ? (
          <View key={key} style={styles.field}>
            <Text style={styles.label}>{label}</Text>
            <View style={styles.pillRow}>
              {options.map((opt) => (
                <TouchableOpacity
                  key={opt}
                  style={[styles.pill, form[key] === opt && styles.pillActive]}
                  onPress={() => update(key, opt)}
                >
                  <Text style={[styles.pillText, form[key] === opt && styles.pillTextActive]}>
                    {opt}
                  </Text>
                </TouchableOpacity>
              ))}
            </View>
          </View>
        ) : (
          <View key={key} style={styles.field}>
            <Text style={styles.label}>
              {label}
              {unit ? <Text style={styles.unit}> ({unit})</Text> : null}
            </Text>
            <TextInput
              style={styles.input}
              value={String(form[key] ?? "")}
              onChangeText={(v) => update(key, v)}
              keyboardType={numeric ? "decimal-pad" : "default"}
              placeholderTextColor={colors.textMuted}
            />
          </View>
        )
      )}

      <TouchableOpacity style={styles.saveBtn} onPress={save} disabled={saving}>
        {saving ? (
          <ActivityIndicator color="#0f172a" />
        ) : (
          <Text style={styles.saveBtnText}>Save & Upload to Fitbit</Text>
        )}
      </TouchableOpacity>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: colors.bg },
  content: { padding: spacing.lg, paddingBottom: 48 },
  note: {
    backgroundColor: colors.card,
    borderRadius: radius.md,
    padding: spacing.md,
    marginBottom: spacing.lg,
    borderLeftWidth: 3,
    borderLeftColor: colors.warning,
  },
  noteText: { color: colors.textSecondary, fontSize: font.sm, lineHeight: 20 },
  field: { marginBottom: spacing.md },
  label: { fontSize: font.sm, fontWeight: "600", color: colors.textSecondary, marginBottom: spacing.xs },
  unit: { fontWeight: "400", color: colors.textMuted },
  input: {
    backgroundColor: colors.card,
    borderRadius: radius.sm,
    borderWidth: 1,
    borderColor: colors.border,
    color: colors.textPrimary,
    fontSize: font.md,
    paddingHorizontal: spacing.md,
    paddingVertical: spacing.sm + 2,
  },
  pillRow: { flexDirection: "row", flexWrap: "wrap", gap: spacing.xs },
  pill: {
    paddingHorizontal: spacing.md,
    paddingVertical: spacing.xs + 2,
    borderRadius: radius.lg,
    borderWidth: 1,
    borderColor: colors.border,
    backgroundColor: colors.card,
  },
  pillActive: { backgroundColor: colors.accent, borderColor: colors.accent },
  pillText: { fontSize: font.sm, color: colors.textSecondary },
  pillTextActive: { color: "#0f172a", fontWeight: "700" },
  saveBtn: {
    backgroundColor: colors.accent,
    borderRadius: radius.md,
    padding: spacing.md + 2,
    alignItems: "center",
    marginTop: spacing.lg,
  },
  saveBtnText: { fontSize: font.lg, fontWeight: "700", color: "#0f172a" },
});
