/** Home-screen shortcut hint for iPhone. iOS shows the shortcut action only in Safari. */

export const IOS_HOME_HINT_DISMISS_KEY: string = "nga_ios_home_hint_dismissed";

export type IosHomeScreenHintKind = "safari" | "open-in-safari";

export interface IosHomeScreenClient {
  readonly userAgent: string;
  readonly platform: string;
  readonly maxTouchPoints: number;
  readonly navigatorStandalone: boolean;
  readonly displayModeStandalone: boolean;
  readonly isNativeApp: boolean;
  readonly dismissed: boolean;
}

const IOS_DEVICE_PATTERN: RegExp = /iPhone|iPad|iPod/i;
const OTHER_IOS_BROWSER_PATTERN: RegExp = /CriOS|FxiOS|EdgiOS|OPiOS|DuckDuckGo/i;

type StorageReader = Pick<Storage, "getItem">;
type StorageWriter = Pick<Storage, "setItem">;

export function isIosHomeScreenHintDismissed(storage: StorageReader): boolean {
  try {
    return storage.getItem(IOS_HOME_HINT_DISMISS_KEY) === "1";
  } catch {
    return false;
  }
}

export function dismissIosHomeScreenHint(storage: StorageWriter): void {
  storage.setItem(IOS_HOME_HINT_DISMISS_KEY, "1");
}

/** iPadOS 13+ reports a Mac platform, so touch points distinguish it from desktop Safari. */
export function isIosDevice(
  client: Pick<IosHomeScreenClient, "userAgent" | "platform" | "maxTouchPoints">,
): boolean {
  if (IOS_DEVICE_PATTERN.test(client.userAgent)) {
    return true;
  }
  return client.platform === "MacIntel" && client.maxTouchPoints > 1;
}

export function iosHomeScreenHintKind(client: IosHomeScreenClient): IosHomeScreenHintKind | null {
  if (
    client.dismissed ||
    client.isNativeApp ||
    client.navigatorStandalone ||
    client.displayModeStandalone
  ) {
    return null;
  }
  if (!isIosDevice(client)) {
    return null;
  }
  if (OTHER_IOS_BROWSER_PATTERN.test(client.userAgent) || !/Safari/i.test(client.userAgent)) {
    return "open-in-safari";
  }
  return "safari";
}

export function readBrowserIosHomeScreenClient(
  nav: Navigator,
  displayModeStandalone: boolean,
  isNativeApp: boolean,
  storage: StorageReader,
): IosHomeScreenClient {
  const withStandalone: Navigator & { standalone?: boolean } = nav;
  return {
    userAgent: nav.userAgent,
    platform: nav.platform,
    maxTouchPoints: nav.maxTouchPoints,
    navigatorStandalone: withStandalone.standalone === true,
    displayModeStandalone,
    isNativeApp,
    dismissed: isIosHomeScreenHintDismissed(storage),
  };
}
