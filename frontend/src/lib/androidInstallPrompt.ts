/** Install prompt for the Play app. Urgent push exists only there, so iPhone and the installed app stay quiet. */

export const ANDROID_INSTALL_PROMPT_DISMISS_KEY: string = "nga_android_install_prompt_dismissed";

export interface AndroidInstallPromptClient {
  readonly userAgent: string;
  readonly isNativeApp: boolean;
  readonly dismissed: boolean;
}

const ANDROID_DEVICE_PATTERN: RegExp = /Android/i;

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

/** True only in an Android browser that has not dismissed the prompt and is not the installed app. */
export function shouldShowAndroidInstallPrompt(client: AndroidInstallPromptClient): boolean {
  if (client.dismissed || client.isNativeApp) {
    return false;
  }
  return ANDROID_DEVICE_PATTERN.test(client.userAgent);
}

export function readBrowserAndroidInstallPromptClient(
  nav: Navigator,
  isNativeApp: boolean,
  storage: StorageReader,
): AndroidInstallPromptClient {
  return {
    userAgent: nav.userAgent,
    isNativeApp,
    dismissed: isAndroidInstallPromptDismissed(storage),
  };
}
