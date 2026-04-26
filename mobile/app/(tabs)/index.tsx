/**
 * Home screen — photo picker / camera → Gemini analysis → Confirm screen.
 * If not authenticated, shows the Fitbit connect button.
 */
import { useEffect, useState, useCallback } from "react";
import {
  View,
  Text,
  StyleSheet,
  TouchableOpacity,
  ActivityIndicator,
  Alert,
  ScrollView,
  Image,
} from "react-native";
import * as ImagePicker from "expo-image-picker";
import * as WebBrowser from "expo-web-browser";
import { useRouter } from "expo-router";
import { useFocusEffect } from "@react-navigation/native";

import { analyzeFood } from "@/services/gemini";
import { getFitbitLoginUrl } from "@/services/api";
import { loadUser } from "@/store/user";
import { colors, spacing, radius, font } from "@/theme";

export default function HomeScreen() {
  const router = useRouter();
  const [userId, setUserId] = useState<string | null>(null);
  const [displayName, setDisplayName] = useState("");
  const [loading, setLoading] = useState(false);
  const [preview, setPreview] = useState<string | null>(null);

  useFocusEffect(
    useCallback(() => {
      loadUser().then((u) => {
        setUserId(u?.userId ?? null);
        setDisplayName(u?.displayName ?? "");
      });
    }, [])
  );

  async function connectFitbit() {
    const url = getFitbitLoginUrl();
    await WebBrowser.openBrowserAsync(url);
    // Deep link in _layout.tsx will handle the callback + navigation
  }

  async function pickImage(fromCamera: boolean) {
    let result: ImagePicker.ImagePickerResult;
    if (fromCamera) {
      const perm = await ImagePicker.requestCameraPermissionsAsync();
      if (!perm.granted) { Alert.alert("Permission needed", "Camera permission required."); return; }
      result = await ImagePicker.launchCameraAsync({ base64: true, quality: 0.7 });
    } else {
      const perm = await ImagePicker.requestMediaLibraryPermissionsAsync();
      if (!perm.granted) { Alert.alert("Permission needed", "Photos permission required."); return; }
      result = await ImagePicker.launchImageLibraryAsync({ base64: true, quality: 0.7, mediaTypes: ImagePicker.MediaTypeOptions.Images });
    }

    if (result.canceled || !result.assets?.[0]) return;

    const asset = result.assets[0];
    if (!asset.base64) { Alert.alert("Error", "Could not read image data."); return; }

    setPreview(asset.uri);
    setLoading(true);
    try {
      const mimeType = asset.mimeType === "image/png" ? "image/png" : "image/jpeg";
      const macros = await analyzeFood(asset.base64, mimeType);
      router.push({ pathname: "/confirm", params: { macros: JSON.stringify(macros), userId } });
    } catch (err: unknown) {
      Alert.alert("Gemini Error", err instanceof Error ? err.message : String(err));
    } finally {
      setLoading(false);
      setPreview(null);
    }
  }

  // ── Not connected ──────────────────────────────────────────────────────────
  if (!userId) {
    return (
      <View style={styles.center}>
        <Text style={styles.logo}>🥗 MacroShim</Text>
        <Text style={styles.subtitle}>
          Connect your Fitbit account to get started.
        </Text>
        <TouchableOpacity style={styles.primaryBtn} onPress={connectFitbit}>
          <Text style={styles.primaryBtnText}>Connect Fitbit</Text>
        </TouchableOpacity>
      </View>
    );
  }

  // ── Connected ──────────────────────────────────────────────────────────────
  return (
    <ScrollView style={styles.container} contentContainerStyle={styles.content}>
      <Text style={styles.greeting}>Hey{displayName ? `, ${displayName}` : ""}! 👋</Text>
      <Text style={styles.heading}>Log a meal</Text>

      {loading ? (
        <View style={styles.analysing}>
          {preview && <Image source={{ uri: preview }} style={styles.previewImg} />}
          <ActivityIndicator size="large" color={colors.accent} style={{ marginTop: spacing.md }} />
          <Text style={styles.analysingText}>Analysing with Gemini…</Text>
        </View>
      ) : (
        <View style={styles.buttonRow}>
          <TouchableOpacity style={styles.bigBtn} onPress={() => pickImage(true)}>
            <Text style={styles.bigBtnIcon}>📷</Text>
            <Text style={styles.bigBtnText}>Take Photo</Text>
          </TouchableOpacity>
          <TouchableOpacity style={styles.bigBtn} onPress={() => pickImage(false)}>
            <Text style={styles.bigBtnIcon}>🖼️</Text>
            <Text style={styles.bigBtnText}>Choose from Gallery</Text>
          </TouchableOpacity>
        </View>
      )}

      <Text style={styles.hint}>
        Snap or upload a photo of your food and Gemini will estimate the macros automatically.
      </Text>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: colors.bg },
  content: { padding: spacing.lg, paddingTop: 60 },
  center: { flex: 1, backgroundColor: colors.bg, alignItems: "center", justifyContent: "center", padding: spacing.xl },
  logo: { fontSize: 40, marginBottom: spacing.md },
  subtitle: { fontSize: font.md, color: colors.textSecondary, textAlign: "center", marginBottom: spacing.xl },
  greeting: { fontSize: font.md, color: colors.textSecondary, marginBottom: spacing.xs },
  heading: { fontSize: font.xxl, fontWeight: "700", color: colors.textPrimary, marginBottom: spacing.xl },
  buttonRow: { gap: spacing.md },
  bigBtn: {
    backgroundColor: colors.card,
    borderRadius: radius.lg,
    padding: spacing.xl,
    alignItems: "center",
    borderWidth: 1,
    borderColor: colors.border,
  },
  bigBtnIcon: { fontSize: 40, marginBottom: spacing.sm },
  bigBtnText: { fontSize: font.lg, fontWeight: "600", color: colors.textPrimary },
  primaryBtn: {
    backgroundColor: colors.accent,
    borderRadius: radius.md,
    paddingHorizontal: spacing.xl,
    paddingVertical: spacing.md,
  },
  primaryBtnText: { fontSize: font.lg, fontWeight: "700", color: "#0f172a" },
  analysing: { alignItems: "center", marginVertical: spacing.xl },
  previewImg: { width: "100%", height: 220, borderRadius: radius.md, resizeMode: "cover" },
  analysingText: { marginTop: spacing.md, fontSize: font.md, color: colors.textSecondary },
  hint: { marginTop: spacing.xl, fontSize: font.sm, color: colors.textMuted, textAlign: "center", lineHeight: 20 },
});
