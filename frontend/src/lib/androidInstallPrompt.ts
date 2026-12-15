/** Install prompt for the Play app. iPhone keeps the home-screen hint, and the installed app stays quiet. */

import { isIosDevice } from "./iosHomeScreenHint";

export const ANDROID_INSTALL_PROMPT_DISMISS_KEY: string = "nga_android_install_prompt_dismissed";

export interface AndroidInstallPromptClient {
  readonly userAgent: string;
  readonly platform: string;
  readonly maxTouchPoints: number;
  readonly isNativeApp: boolean;
  readonly dismissed: boolean;
}

type StorageReader = Pick<Storage, "getItem">;
type StorageWriter = Pick<Storage, "setItem">;

export function isAndroidInstallPromptDismissed(storage: StorageReader): boolean {
  try {
    return storage.getItem(ANDROID_INSTALL_PROMPT_DISMISS_KEY) === "1";
  } catch {
    return false;
  }
}

export function dismissAndroidInstallPrompt(storage: StorageWriter): void {
  storage.setItem(ANDROID_INSTALL_PROMPT_DISMISS_KEY, "1");
}

/** Desktop and Android browsers. iPhone already explains the home-screen shortcut. */
export function shouldShowAndroidInstallPrompt(client: AndroidInstallPromptClient): boolean {
  if (client.dismissed || client.isNativeApp || isIosDevice(client)) {
    return false;
  }
  return true;
}

export function readBrowserAndroidInstallPromptClient(
  nav: Navigator,
  isNativeApp: boolean,
  storage: StorageReader,
): AndroidInstallPromptClient {
  return {
    userAgent: nav.userAgent,
    platform: nav.platform,
    maxTouchPoints: nav.maxTouchPoints,
    isNativeApp,
    dismissed: isAndroidInstallPromptDismissed(storage),
  };
}
