import type { OnboardingStatus, OnboardingStep } from "@/lib/onboardingTypes";

/** The wizard steps the user sees, each covering one or more backend steps. */
const STEP_GROUPS: { label: string; steps: OnboardingStep[] }[] = [
  { label: "Conectar Gmail", steps: ["welcome", "connect_gmail"] },
  { label: "Elegir bancos", steps: ["banks"] },
  { label: "Buscar estados de cuenta", steps: ["discover"] },
  { label: "Abrir los PDF", steps: ["passwords"] },
  { label: "Armar tu calendario", steps: ["analyze", "plan"] },
  { label: "WhatsApp", steps: ["whatsapp"] },
];

export const STEP_LABELS = STEP_GROUPS.map((group) => group.label);
export const STEP_TOTAL = STEP_GROUPS.length;

export type StepPosition = {
  /** Zero-based index of the current group; STEP_TOTAL when finished. */
  index: number;
  label: string;
  upNext: string[];
};

export function stepPosition(
  step: OnboardingStep,
  status: OnboardingStatus,
): StepPosition {
  const found = STEP_GROUPS.findIndex((group) => group.steps.includes(step));
  if (status === "completed" || found === -1) {
    return { index: STEP_TOTAL, label: "Listo", upNext: [] };
  }
  return {
    index: found,
    label: STEP_GROUPS[found].label,
    upNext: STEP_GROUPS.slice(found + 1).map((group) => group.label),
  };
}
