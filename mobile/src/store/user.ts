import AsyncStorage from "@react-native-async-storage/async-storage";

const USER_ID_KEY = "fitbitshim_user_id";
const DISPLAY_NAME_KEY = "fitbitshim_display_name";

export async function saveUser(userId: string, displayName: string): Promise<void> {
  await AsyncStorage.multiSet([
    [USER_ID_KEY, userId],
    [DISPLAY_NAME_KEY, displayName],
  ]);
}

export async function loadUser(): Promise<{ userId: string; displayName: string } | null> {
  const [[, userId], [, displayName]] = await AsyncStorage.multiGet([
    USER_ID_KEY,
    DISPLAY_NAME_KEY,
  ]);
  if (!userId) return null;
  return { userId, displayName: displayName ?? "" };
}

export async function clearUser(): Promise<void> {
  await AsyncStorage.multiRemove([USER_ID_KEY, DISPLAY_NAME_KEY]);
}
