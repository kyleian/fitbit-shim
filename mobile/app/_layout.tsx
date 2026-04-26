import { useEffect } from "react";
import { Stack } from "expo-router";
import * as Linking from "expo-linking";
import * as WebBrowser from "expo-web-browser";
import { useRouter } from "expo-router";
import { saveUser } from "@/store/user";

WebBrowser.maybeCompleteAuthSession();

export default function RootLayout() {
  const router = useRouter();

  useEffect(() => {
    // Handle fitbitshim://auth?user_id=...&display_name=... deep link
    const handleUrl = async (url: string) => {
      const parsed = Linking.parse(url);
      if (parsed.path === "auth" && parsed.queryParams?.user_id) {
        const userId = parsed.queryParams.user_id as string;
        const displayName = (parsed.queryParams.display_name as string) ?? "";
        await saveUser(userId, displayName);
        router.replace("/(tabs)/");
      }
    };

    // App opened via deep link
    Linking.getInitialURL().then((url) => {
      if (url) handleUrl(url);
    });

    // App already open, deep link received
    const sub = Linking.addEventListener("url", ({ url }) => handleUrl(url));
    return () => sub.remove();
  }, [router]);

  return (
    <Stack screenOptions={{ headerShown: false }}>
      <Stack.Screen name="(tabs)" />
      <Stack.Screen
        name="confirm"
        options={{
          presentation: "modal",
          headerShown: true,
          headerTitle: "Confirm Macros",
          headerStyle: { backgroundColor: "#0f172a" },
          headerTintColor: "#f1f5f9",
        }}
      />
    </Stack>
  );
}
