import { expect, test } from "vitest";

import { formatBytes, formatDiskLine, formatLoadAverage, formatMemoryLine, formatUptime } from "./hostStatusUi";

const MIB: number = 1024 ** 2;
const GIB: number = 1024 ** 3;

test("formatBytes uses mebibytes below one gibibyte", () => {
  expect(formatBytes(10 * MIB)).toBe("10 МБ");
  expect(formatBytes(1.5 * GIB)).toBe("1.5 ГБ");
});

test("formatDiskLine marks low free space", () => {
  expect(
    formatDiskLine({
      path: "/",
      total_bytes: 100 * MIB,
      used_bytes: 90 * MIB,
      free_bytes: 10 * MIB,
      low_space: true,
    }),
  ).toBe("свободно 10 МБ из 100 МБ (10 %) — мало места");
});

test("formatMemoryLine stays plain when memory is comfortable", () => {
  expect(
    formatMemoryLine({
      total_bytes: 8 * GIB,
      available_bytes: 2 * GIB,
      low_memory: false,
    }),
  ).toBe("доступно 2.0 ГБ из 8.0 ГБ (25 %)");
});

test("formatLoadAverage and uptime use a dash when the OS has no reading", () => {
  expect(formatLoadAverage(null)).toBe("—");
  expect(formatUptime(null)).toBe("—");
  expect(formatLoadAverage({ load_1m: 0.5, load_5m: 0.4, load_15m: 0.32 })).toBe("0.50 / 0.40 / 0.32");
  expect(formatUptime(90000)).toBe("1 д 1 ч");
  expect(formatUptime(125)).toBe("2 мин");
});
