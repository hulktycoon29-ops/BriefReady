import type { DeliverableItem, EditableBrief } from "@/types/results";

export function createInitialDeliverables(labels: string[]): DeliverableItem[] {
  return labels.map((label, index) => ({
    id: `confirmed-${index}-${label.toLowerCase().replace(/[^a-z0-9]+/g, "-")}`,
    label,
    completed: false,
    source: "confirmed",
  }));
}

export function mergeDeliverablesWithResponse(
  currentDeliverables: DeliverableItem[],
  confirmedLabelsFromApi: string[]
): DeliverableItem[] {
  const customItems = currentDeliverables.filter((item) => item.source === "custom");
  const existingCompletedByLabel = new Map(
    currentDeliverables
      .filter((item) => item.source === "confirmed")
      .map((item) => [item.label, item.completed])
  );

  const nextConfirmed: DeliverableItem[] = confirmedLabelsFromApi.map(
    (label, index) => ({
      id: `confirmed-${index}-${label.toLowerCase().replace(/[^a-z0-9]+/g, "-")}`,
      label,
      completed: existingCompletedByLabel.get(label) ?? false,
      source: "confirmed",
    })
  );

  return [...nextConfirmed, ...customItems];
}

export function formatFinalBriefText(brief: EditableBrief): string {
  return [
    "PROJECT BRIEF — BRIEFREADY",
    "==========================",
    `Project Overview: ${brief.projectOverview}`,
    `Project Domain: ${brief.projectDomain}`,
    `Pages: ${brief.pages}`,
    `Features: ${brief.features}`,
    `Design Preferences: ${brief.designPreferences}`,
    `Timeline: ${brief.timeline}`,
    `Content & Image Responsibilities: ${brief.contentResponsibilities}`,
  ].join("\n");
}
