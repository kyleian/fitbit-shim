/**
 * Settings screen — shows current account, API URL override, sign out.
 */
import { useCallback, useState } from "react";
import {
  View,
  Text,
  StyleSheet,
  TouchableOpacity,
  TextInput,
  Alert,
  ScrollView,
} from "react-native";
import { useFocusEffect } from "@react-navigation/native";
import AsyncStorage from "@react-native-async-storage/async-storage";
import * as WebBrowser from "expo-web-browser";
import { clearUser, loadUser } from "@/store/user";
import { getFitbitLoginUrl } from "@/services/api";
import { colors, spacing, radius, font } from "@/theme";

const API_URL_KEY = "fitbitshim_api_url";

export default function SettingsScreen() {
  const [userId, setUserId] = useState<string | null>(null);
  const [displayName, setDisplayName] = useState("");
  const [apiUrl, setApiUrl] = useState("");

  useFocusEffect(
    useCallback(() => {
      Promise.all([loadUser(), AsyncStorage.getItem(API_URL_KEY)]).then(
        ([user, url]) => {
          setUserId(user?.userId ?? null);
          setDisplayName(user?.displayName ?? "");
          setApiUrl(url ?? "");
        }
      );
    }, [])
  );

  async function saveApiUrl() {
    await AsyncStorage.setItem(API_URL_KEY, apiUrl.trim());
    Alert.alert("Saved", "API URL updated. Restart the app for changes to take effect.");
  }

  async function signOut() {
    Alert.alert("Sign out", "This will disconnect your Fitbit account from this app.", [
      { text: "Cancel", style: "cancel" },
      {
        text: "Sign out",
        style: "destructive",
        onPress: async () => {
          await clearUser();
          setUserId(null);
          setDisplayName("");
        },
      },
    ]);
  }

  async function reconnect() {
    const url = getFitbitLoginUrl();
    await WebBrowser.openBrowserAsync(url);
  }

  return (
    <ScrollView style={styles.container} contentContainerStyle={styles.content}>
      <Text style={styles.heading}>Settings</Text>

      {/* Account card */}
      <View style={styles.card}>
        <Text style={styles.sectionTitle}>Fitbit Account</Text>
        {userId ? (
          <>
            <Text style={styles.value}>{displayName || "Connected"}</Text>
            <Text style={styles.muted}>{userId}</Text>
            <TouchableOpacity style={styles.dangerBtn} onPress={signOut}>
              <Text style={styles.dangerBtnText}>Disconnect Fitbit</Text>
            </TouchableOpacity>
          </>
        ) : (
          <>
            <Text style={styles.muted}>Not connected</Text>
            <TouchableOpacity style={styles.primaryBtn} onPress={reconnect}>
              <Text style={styles.primaryBtnText}>Connect Fitbit</Text>
            </TouchableOpacity>
          </>
        )}
      </View>

      {/* API URL override */}
      <View style={styles.card}>
        <Text style={styles.sectionTitle}>API Server URL</Text>
        <Text style={styles.muted}>
          Override if you've deployed to a server. Leave blank to use the default.
        </Text>
        <TextInput
          style={styles.input}
          value={apiUrl}
          onChangeText={setApiUrl}
          placeholder="https://your-server.com"
          placeholderTextColor={colors.textMuted}
          autoCapitalize="none"
          autoCorrect={false}
          keyboardType="url"
        />
        <TouchableOpacity style={styles.secondaryBtn} onPress={saveApiUrl}>
          <Text style={styles.secondaryBtnText}>Save URL</Text>
        </TouchableOpacity>
      </View>

      <Text style={styles.footer}>MacroShim v1.0.0</Text>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: colors.bg },
  content: { padding: spacing.lg, paddingTop: 60, paddingBottom: 48 },
  heading: { fontSize: font.xxl, fontWeight: "700", color: colors.textPrimary, marginBottom: spacing.xl },
  card: {
    backgroundColor: colors.card,
    borderRadius: radius.md,
    padding: spacing.lg,
    marginBottom: spacing.md,
    borderWidth: 1,
    borderColor: colors.border,
    gap: spacing.sm,
  },
  sectionTitle: { fontSize: font.md, fontWeight: "700", color: colors.textPrimary },
  value: { fontSize: font.lg, fontWeight: "600", color: colors.textPrimary },
  muted: { fontSize: font.sm, color: colors.textMuted, lineHeight: 20 },
  input: {
    backgroundColor: colors.bg,
    borderRadius: radius.sm,
    borderWidth: 1,
    borderColor: colors.border,
    color: colors.textPrimary,
    fontSize: font.md,
    paddingHorizontal: spacing.md,
    paddingVertical: spacing.sm + 2,
  },
  primaryBtn: {
    backgroundColor: colors.accent,
    borderRadius: radius.sm,
    padding: spacing.md,
    alignItems: "center",
  },
  primaryBtnText: { fontSize: font.md, fontWeight: "700", color: "#0f172a" },
  secondaryBtn: {
    backgroundColor: colors.border,
    borderRadius: radius.sm,
    padding: spacing.md,
    alignItems: "center",
  },
  secondaryBtnText: { fontSize: font.md, fontWeight: "600", color: colors.textPrimary },
  dangerBtn: {
    backgroundColor: "transparent",
    borderRadius: radius.sm,
    padding: spacing.md,
    alignItems: "center",
    borderWidth: 1,
    borderColor: colors.error,
  },
  dangerBtnText: { fontSize: font.md, fontWeight: "600", color: colors.error },
  footer: { textAlign: "center", color: colors.textMuted, fontSize: font.sm, marginTop: spacing.xl },
});
