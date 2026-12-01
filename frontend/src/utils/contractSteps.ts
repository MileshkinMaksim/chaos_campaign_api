import type { CommandRights, ContractTerms, SalvageRights, SupportRights } from '../types';

export interface StepDefinition<T> {
  step: number;
  label: string;
  value: T;
  percent?: number;
}

export const BASE_PAY_STEPS: StepDefinition<number>[] = [
  { step: 1, label: '50%', value: 50 },
  { step: 2, label: '55%', value: 55 },
  { step: 3, label: '60%', value: 60 },
  { step: 4, label: '70%', value: 70 },
  { step: 5, label: '80%', value: 80 },
  { step: 6, label: '90%', value: 90 },
  { step: 7, label: '100%', value: 100 },
  { step: 8, label: '110%', value: 110 },
  { step: 9, label: '120%', value: 120 },
  { step: 10, label: '130%', value: 130 },
  { step: 11, label: '140%', value: 140 },
  { step: 12, label: '150%', value: 150 },
  { step: 13, label: '160%', value: 160 },
  { step: 14, label: '170%', value: 170 },
  { step: 15, label: '180%', value: 180 },
  { step: 16, label: '190%', value: 190 },
  { step: 17, label: '200%', value: 200 },
];

export const COMMAND_RIGHTS_STEPS: StepDefinition<CommandRights>[] = [
  { step: 3, label: 'Integrated', value: 'Integrated' },
  { step: 7, label: 'House', value: 'House' },
  { step: 8, label: 'Liaison', value: 'Liaison' },
  { step: 11, label: 'Independent', value: 'Independent' },
];

export const SALVAGE_RIGHTS_STEPS: StepDefinition<SalvageRights>[] = [
  { step: 1, label: 'None (0%)', value: 'None', percent: 0 },
  { step: 3, label: 'Exchange', value: 'Exchange', percent: 0 },
  { step: 4, label: 'Percent 10%', value: 'Percent', percent: 10 },
  { step: 5, label: 'Percent 20%', value: 'Percent', percent: 20 },
  { step: 6, label: 'Percent 30%', value: 'Percent', percent: 30 },
  { step: 7, label: 'Percent 40%', value: 'Percent', percent: 40 },
  { step: 8, label: 'Percent 50%', value: 'Percent', percent: 50 },
  { step: 9, label: 'Percent 60%', value: 'Percent', percent: 60 },
  { step: 10, label: 'Percent 70%', value: 'Percent', percent: 70 },
  { step: 11, label: 'Percent 80%', value: 'Percent', percent: 80 },
  { step: 12, label: 'Percent 90%', value: 'Percent', percent: 90 },
  { step: 13, label: 'Full (100%)', value: 'Full', percent: 100 },
];

export const SUPPORT_RIGHTS_STEPS: StepDefinition<SupportRights>[] = [
  { step: 1, label: 'None (0%)', value: 'None', percent: 0 },
  { step: 2, label: 'Straight 20%', value: 'Straight', percent: 20 },
  { step: 3, label: 'Straight 40%', value: 'Straight', percent: 40 },
  { step: 4, label: 'Straight 60%', value: 'Straight', percent: 60 },
  { step: 5, label: 'Straight 70%', value: 'Straight', percent: 70 },
  { step: 6, label: 'Straight 80%', value: 'Straight', percent: 80 },
  { step: 7, label: 'Straight 90%', value: 'Straight', percent: 90 },
  { step: 8, label: 'Straight 100%', value: 'Straight', percent: 100 },
  { step: 9, label: 'Battle 10%', value: 'Battle', percent: 10 },
  { step: 10, label: 'Battle 20%', value: 'Battle', percent: 20 },
  { step: 11, label: 'Battle 30%', value: 'Battle', percent: 30 },
  { step: 12, label: 'Battle 40%', value: 'Battle', percent: 40 },
  { step: 13, label: 'Battle 60%', value: 'Battle', percent: 60 },
  { step: 14, label: 'Battle 80%', value: 'Battle', percent: 80 },
  { step: 15, label: 'Battle 100%', value: 'Battle', percent: 100 },
];

export const TRANSPORT_STEPS: StepDefinition<number>[] = [
  { step: 5, label: '0%', value: 0 },
  { step: 6, label: '25%', value: 25 },
  { step: 7, label: '50%', value: 50 },
  { step: 8, label: '75%', value: 75 },
  { step: 9, label: '100%', value: 100 },
];

export function calculateNegotiationBalance(
  baseTerms: ContractTerms,
  currentTerms: ContractTerms,
  reputationScore: number,
  scale: number
) {
  const pairs: [number | null | undefined, number | null | undefined][] = [
    [baseTerms.base_pay_step, currentTerms.base_pay_step],
    [baseTerms.command_rights_step, currentTerms.command_rights_step],
    [baseTerms.salvage_rights_step, currentTerms.salvage_rights_step],
    [baseTerms.support_rights_step, currentTerms.support_rights_step],
    [baseTerms.transport_step, currentTerms.transport_step],
  ];

  let positiveSteps = 0;
  let sacrificedSteps = 0;
  let exceedsMaxIncrease = false;

  for (const [baseStep, reqStep] of pairs) {
    if (baseStep == null || reqStep == null) continue;
    const delta = reqStep - baseStep;
    if (delta > scale) {
      exceedsMaxIncrease = true;
    }
    if (delta > 0) positiveSteps += delta;
    if (delta < 0) sacrificedSteps += Math.abs(delta);
  }

  const bonusFromSacrifice = Math.min(sacrificedSteps, 4) >> 1;
  const requiredReputation = Math.max(0, positiveSteps - bonusFromSacrifice);
  const maxUsableReputation = Math.min(reputationScore, 2 * scale);
  const isValid = !exceedsMaxIncrease && requiredReputation <= maxUsableReputation;

  return {
    positiveSteps,
    sacrificedSteps,
    bonusFromSacrifice,
    requiredReputation,
    maxUsableReputation,
    exceedsMaxIncrease,
    isValid,
  };
}