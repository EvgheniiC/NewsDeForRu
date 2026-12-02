import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, test } from "vitest";

import { ServerPipelinePanels } from "./ServerPipelinePanels";
import type { HostStatusResponse } from "../types/hostStatus";
import type { HealthResponse } from "../types/pipeline";

afterEach(() => {
  cleanup();
});

const MIB: number = 1024 * 1024;

const HEALTH_OK: HealthResponse = {
  status: "ok",
  database: "ok",
  last_pipeline_run_at: "2026-09-13T08:03:10Z",
  last_pipeline_ok: true,
  last_pipeline_run_id: "fd9c898a-7ff3-45d3-8c75-9d667cfd094f",
  pipeline_scheduler: "enabled"
};

const HOST_OK: HostStatusResponse = {
  disk: {
    path: "/",
    total_bytes: 100 * MIB,
    used_bytes: 90 * MIB,
    free_bytes: 10 * MIB,
    low_space: true
  },
  memory: {
    total_bytes: 8 * MIB * 1024,
    available_bytes: 2 * MIB * 1024,
    low_memory: false
  },
  load: null,
  uptime_seconds: 125
};

test("ServerPipelinePanels shows health status and pipeline run for staff", () => {
  render(
    <ServerPipelinePanels
      canRunPipeline={true}
      health={HEALTH_OK}
      healthError=""
      host={HOST_OK}
      hostError=""
      lastManualRun={null}
      pipelineHttpError=""
      pipelineNetworkError=""
      pipelineOkMessage={null}
      pipelineRunning={false}
      onRefresh={() => undefined}
    />
  );

  expect(screen.getByRole("heading", { name: "Состояние сервера" })).toBeTruthy();
  expect(screen.getByRole("heading", { name: "Последний ручной запуск pipeline" })).toBeTruthy();
  expect(screen.getByRole("button", { name: "Обновить через pipeline" })).toBeTruthy();
  expect(screen.getByText("свободно 10 МБ из 100 МБ (10 %) — мало места").className).toContain("health-warn");
  expect(screen.getByText("доступно 2.0 ГБ из 8.0 ГБ (25 %)")).toBeTruthy();
  expect(screen.getByText("2 мин")).toBeTruthy();
});

test("ServerPipelinePanels hides pipeline run when the account cannot start it", () => {
  render(
    <ServerPipelinePanels
      canRunPipeline={false}
      health={HEALTH_OK}
      healthError=""
      host={null}
      hostError=""
      lastManualRun={null}
      pipelineHttpError=""
      pipelineNetworkError=""
      pipelineOkMessage={null}
      pipelineRunning={false}
      onRefresh={() => undefined}
    />
  );

  expect(screen.getByRole("heading", { name: "Состояние сервера" })).toBeTruthy();
  expect(screen.queryByRole("heading", { name: "Последний ручной запуск pipeline" })).toBeNull();
  expect(screen.getByText("Загрузка ресурсов сервера…")).toBeTruthy();
});
