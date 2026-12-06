import topicCoversManifest from "../data/topicCoversManifest.json";
import type { CoverTag, NewsTopic } from "../types/news";

type TopicCoverManifest = Record<string, readonly string[]>;

const MANIFEST: TopicCoverManifest = topicCoversManifest as TopicCoverManifest;

/** Credit shown under topic-pool photos (not publisher photos). */
export const TOPIC_COVER_CREDIT_RU: string = "Фото: Pexels";

/**
 * Bump when cover JPEGs are replaced but filenames stay the same.
 * Browsers and Telegram keep the previous bytes for an unchanged URL.
 * Keep in sync with TOPIC_COVER_ASSET_VERSION in backend topic_covers.py.
 */
export const TOPIC_COVER_ASSET_VERSION: string = "20261206";

function coverPath(poolKey: string, filename: string): string {
  return `/topic-covers/${poolKey}/${filename}?v=${TOPIC_COVER_ASSET_VERSION}`;
}

function pickCoverPath(poolKey: string, newsId: number): string | null {
  const files: readonly string[] = MANIFEST[poolKey] ?? [];
  if (files.length === 0) {
    return null;
  }
  const index: number = Math.abs(Math.trunc(newsId)) % files.length;
  return coverPath(poolKey, files[index]);
}

/**
 * Stable cover URL for a news item.
 * Prefers the illustration tag folder; falls back to the public feed topic pool.
 */
export function newsTopicCoverSrc(
  topic: NewsTopic,
  newsId: number,
  coverTag?: CoverTag | null,
): string {
  if (coverTag) {
    const tagged: string | null = pickCoverPath(coverTag, newsId);
    if (tagged !== null) {
      return tagged;
    }
  }
  const fromTopic: string | null = pickCoverPath(topic, newsId);
  if (fromTopic !== null) {
    return fromTopic;
  }
  return coverPath(topic, "001.jpg");
}
