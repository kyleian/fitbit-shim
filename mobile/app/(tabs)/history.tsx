/**
 * History screen — shows food logs and their Fitbit upload job status.
 * Allows manual retry of failed / dead jobs.
 */
import { useCallback, useState } from "react";
import {
  View,
  Text,
  FlatList,
  StyleSheet,
  TouchableOpacity,
  ActivityIndicator,
  Alert,
  RefreshControl,
} from "react-native";
import { useFocusEffect } from "@react-navigation/native";
import { listFoodLogs, listJobs, retryJob, type FoodLog, type UploadJob } from "@/services/api";
import { loadUser } from "@/store/user";
import { colors, spacing, radius, font } from "@/theme";

type JobStatus = UploadJob["status"];

const STATUS_COLOR: Record<JobStatus, string> = {
  pending: colors.textMuted,
  running: colors.accent,
  success: colors.success,
  failed: colors.warning,
  dead: colors.error,
};

const STATUS_ICON: Record<JobStatus, string> = {
  pending: "⏳",
  running: "🔄",
  success: "✅",
  failed: "⚠️",
  dead: "💀",
};

interface LogWithJob extends FoodLog {
  job?: UploadJob;
}

export default function HistoryScreen() {
  const [logs, setLogs] = useState<LogWithJob[]>([]);
  const [loading, setLoading] = useState(true);
  const [userId, setUserId] = useState<string | null>(null);
  const [retrying, setRetrying] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    setLoading(true);
    try {
      const user = await loadUser();
      if (!user) { setLogs([]); setLoading(false); return; }
      setUserId(user.userId);

      const [foodLogs, jobs] = await Promise.all([
        listFoodLogs(user.userId),
        listJobs(user.userId),
      ]);

      const jobMap = new Map(jobs.map((j) => [j.food_log_id, j]));
      setLogs(foodLogs.map((l) => ({ ...l, job: jobMap.get(l.id) })));
    } catch (err: unknown) {
      Alert.alert("Error", err instanceof Error ? err.message : String(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useFocusEffect(useCallback(() => { refresh(); }, [refresh]));

  async function handleRetry(log: LogWithJob) {
    if (!userId || !log.job) return;
    setRetrying(log.job.id);
    try {
      await retryJob(userId, log.job.id);
      await refresh();
    } catch (err: unknown) {
      Alert.alert("Retry failed", err instanceof Error ? err.message : String(err));
    } finally {
      setRetrying(null);
    }
  }

  if (loading) {
    return (
      <View style={styles.center}>
        <ActivityIndicator size="large" color={colors.accent} />
      </View>
    );
  }

  if (!userId) {
    return (
      <View style={styles.center}>
        <Text style={styles.empty}>Connect Fitbit on the Log Food tab first.</Text>
      </View>
    );
  }

  if (logs.length === 0) {
    return (
      <View style={styles.center}>
        <Text style={styles.empty}>No logs yet. Snap a meal! 📷</Text>
      </View>
    );
  }

  return (
    <FlatList
      style={styles.container}
      contentContainerStyle={styles.list}
      data={logs}
      keyExtractor={(item) => item.id}
      refreshControl={<RefreshControl refreshing={loading} onRefresh={refresh} tintColor={colors.accent} />}
      renderItem={({ item }) => {
        const status = item.job?.status ?? "pending";
        const canRetry = status === "failed" || status === "dead";
        return (
          <View style={styles.card}>
            <View style={styles.cardHeader}>
              <Text style={styles.foodName} numberOfLines={1}>{item.food_name}</Text>
              <Text style={[styles.statusBadge, { color: STATUS_COLOR[status] }]}>
                {STATUS_ICON[status]} {status}
              </Text>
            </View>
            <Text style={styles.date}>{item.log_date} · {item.meal_type ?? "—"}</Text>
            <View style={styles.macroRow}>
              <MacroPill label="Cal" value={item.calories} unit="kcal" />
              <MacroPill label="P" value={item.protein_g} unit="g" />
              <MacroPill label="C" value={item.carbs_g} unit="g" />
              <MacroPill label="F" value={item.fat_g} unit="g" />
            </View>
            {item.job?.last_error && (
              <Text style={styles.errorText} numberOfLines={2}>{item.job.last_error}</Text>
            )}
            {canRetry && (
              <TouchableOpacity
                style={styles.retryBtn}
                onPress={() => handleRetry(item)}
                disabled={retrying === item.job?.id}
              >
                {retrying === item.job?.id
                  ? <ActivityIndicator size="small" color="#0f172a" />
                  : <Text style={styles.retryText}>Retry Upload</Text>}
              </TouchableOpacity>
            )}
          </View>
        );
      }}
    />
  );
}

function MacroPill({ label, value, unit }: { label: string; value: number | null; unit: string }) {
  return (
    <View style={styles.macroPill}>
      <Text style={styles.macroLabel}>{label}</Text>
      <Text style={styles.macroValue}>{value != null ? Math.round(value) : "—"}<Text style={styles.macroUnit}>{unit}</Text></Text>
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: colors.bg },
  list: { padding: spacing.md, gap: spacing.md, paddingBottom: 40 },
  center: { flex: 1, backgroundColor: colors.bg, alignItems: "center", justifyContent: "center" },
  empty: { fontSize: font.md, color: colors.textMuted },
  card: {
    backgroundColor: colors.card,
    borderRadius: radius.md,
    padding: spacing.md,
    borderWidth: 1,
    borderColor: colors.border,
  },
  cardHeader: { flexDirection: "row", justifyContent: "space-between", alignItems: "center", marginBottom: spacing.xs },
  foodName: { fontSize: font.md, fontWeight: "700", color: colors.textPrimary, flex: 1 },
  statusBadge: { fontSize: font.sm, fontWeight: "600", marginLeft: spacing.sm },
  date: { fontSize: font.sm, color: colors.textMuted, marginBottom: spacing.sm },
  macroRow: { flexDirection: "row", gap: spacing.sm },
  macroPill: {
    backgroundColor: colors.bg,
    borderRadius: radius.sm,
    paddingHorizontal: spacing.sm,
    paddingVertical: spacing.xs,
    alignItems: "center",
  },
  macroLabel: { fontSize: 10, color: colors.textMuted, fontWeight: "600" },
  macroValue: { fontSize: font.sm, color: colors.textPrimary, fontWeight: "700" },
  macroUnit: { fontSize: 10, color: colors.textMuted },
  errorText: { marginTop: spacing.sm, fontSize: font.sm, color: colors.error },
  retryBtn: {
    marginTop: spacing.sm,
    backgroundColor: colors.warning,
    borderRadius: radius.sm,
    padding: spacing.sm,
    alignItems: "center",
  },
  retryText: { fontSize: font.sm, fontWeight: "700", color: "#0f172a" },
});
