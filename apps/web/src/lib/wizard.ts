export type WizardStep = 1 | 2 | 3;

export interface WizardValidity {
  resumeReady: boolean;
  jdReady: boolean;
}

/** You cannot leave a step until its own input is valid. */
export function canAdvance(step: WizardStep, validity: WizardValidity): boolean {
  if (step === 1) {
    return validity.resumeReady;
  }
  if (step === 2) {
    return validity.jdReady;
  }
  return false;
}

export function nextStep(step: WizardStep): WizardStep {
  return step === 1 ? 2 : 3;
}

export function previousStep(step: WizardStep): WizardStep {
  return step === 3 ? 2 : 1;
}
