import React, { useState } from 'react';
import type { ContractResponse, ContractTerms } from '../../types';
import {
  BASE_PAY_STEPS,
  COMMAND_RIGHTS_STEPS,
  SALVAGE_RIGHTS_STEPS,
  SUPPORT_RIGHTS_STEPS,
  TRANSPORT_STEPS,
  calculateNegotiationBalance,
} from '../../utils/contractSteps';
import { X, Handshake, AlertTriangle, ShieldCheck, Lock, ArrowUp, ArrowDown } from 'lucide-react';

interface ContractNegotiationModalProps {
  contract: ContractResponse;
  userReputation: number;
  isOpen: boolean;
  onClose: () => void;
  onConfirmTerms: (scale: number, terms: ContractTerms) => Promise<void>;
  isPending: boolean;
}

export const ContractNegotiationModal: React.FC<ContractNegotiationModalProps> = ({
  contract,
  userReputation,
  isOpen,
  onClose,
  onConfirmTerms,
  isPending,
}) => {
  const [scale, setScale] = useState<number>(1);
  const [terms, setTerms] = useState<ContractTerms>({ ...contract.terms });
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  if (!isOpen) return null;

  const rules = contract.negotiation_rules || {};
  const nonnegotiable = new Set<string>(rules.nonnegotiable_fields || []);
  const balance = calculateNegotiationBalance(contract.terms, terms, userReputation, scale);

  const isLocked = (field: string) =>
    nonnegotiable.has(field) || nonnegotiable.has(`${field}_step`);

  const shiftStep = <T,>(
    list: { step: number; label: string; value: T; percent?: number }[],
    currentStep: number | null | undefined,
    direction: -1 | 1,
    minRuleKey: string
  ) => {
    const idx = list.findIndex((item) => item.step === currentStep);
    if (idx === -1) return null;
    const next = list[idx + direction];
    if (!next) return null;
    const minAllowed = rules[minRuleKey];
    if (minAllowed !== undefined && next.step < minAllowed) return null;
    return next;
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMessage(null);
    try {
      await onConfirmTerms(scale, terms);
      onClose();
    } catch (err: any) {
      const detail = err?.response?.data?.detail;
      setErrorMessage(
        typeof detail === 'string'
          ? detail
          : detail?.message || 'Условия отклонены нанимателем'
      );
    }
  };

  const renderStepDelta = (base?: number | null, current?: number | null) => {
    if (base == null || current == null || base === current) return null;
    const delta = current - base;
    return (
      <span
        className={`text-[10px] font-mono px-1.5 py-0.5 rounded font-bold ${
          delta > 0
            ? 'bg-emerald-950 text-emerald-400 border border-emerald-500/40'
            : 'bg-amber-950 text-amber-400 border border-amber-500/40'
        }`}
      >
        {delta > 0 ? `+${delta} шаг` : `${delta} шаг`}
      </span>
    );
  };

  const prevBasePay = shiftStep(BASE_PAY_STEPS, terms.base_pay_step, -1, 'min_base_pay_step');
  const nextBasePay = shiftStep(BASE_PAY_STEPS, terms.base_pay_step, 1, 'min_base_pay_step');

  const prevCommand = shiftStep(COMMAND_RIGHTS_STEPS, terms.command_rights_step, -1, 'min_command_rights_step');
  const nextCommand = shiftStep(COMMAND_RIGHTS_STEPS, terms.command_rights_step, 1, 'min_command_rights_step');

  const prevSalvage = shiftStep(SALVAGE_RIGHTS_STEPS, terms.salvage_rights_step, -1, 'min_salvage_rights_step');
  const nextSalvage = shiftStep(SALVAGE_RIGHTS_STEPS, terms.salvage_rights_step, 1, 'min_salvage_rights_step');

  const prevSupport = shiftStep(SUPPORT_RIGHTS_STEPS, terms.support_rights_step, -1, 'min_support_rights_step');
  const nextSupport = shiftStep(SUPPORT_RIGHTS_STEPS, terms.support_rights_step, 1, 'min_support_rights_step');

  const prevTransport = shiftStep(TRANSPORT_STEPS, terms.transport_step, -1, 'min_transport_step');
  const nextTransport = shiftStep(TRANSPORT_STEPS, terms.transport_step, 1, 'min_transport_step');

  const monthlyBasePayPreview = Math.round(500 * scale * (terms.base_payment_percent / 100));

  return (
    <div className="fixed inset-0 z-50 bg-slate-950/85 backdrop-blur-sm flex items-center justify-center p-4 overflow-y-auto">
      <div className="bg-bt-card border border-bt-border rounded-xl max-w-2xl w-full p-6 space-y-5 shadow-2xl text-left">
        {/* Заголовок */}
        <div className="flex justify-between items-start gap-3 border-b border-bt-border pb-4">
          <div className="flex items-start gap-2.5 min-w-0">
            <Handshake className="w-6 h-6 text-bt-amber shrink-0 mt-0.5" />
            <div className="min-w-0">
              <h2 className="text-lg font-bold text-white leading-tight">Переговоры по контракту</h2>
              <p className="text-xs text-slate-400 mt-0.5 truncate">
                {contract.title} — {contract.employer}
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="text-slate-400 hover:text-white p-1 rounded transition-colors shrink-0"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Масштаб контракта (Scale) и баланс репутации */}
        <div className="grid grid-cols-1 md:grid-cols-3 gap-3 bg-slate-900 p-3.5 rounded-lg border border-bt-border/70 text-xs text-left">
          <div>
            <span className="text-slate-400 block text-[10px] uppercase font-bold mb-1">
              Масштаб (Scale)
            </span>
            <div className="flex gap-1.5">
              {[1, 2, 3].map((s) => (
                <button
                  key={s}
                  type="button"
                  onClick={() => setScale(s)}
                  className={`flex-1 py-1 rounded font-mono font-bold border transition-colors ${
                    scale === s
                      ? 'bg-bt-amber text-slate-950 border-bt-amber'
                      : 'bg-slate-800 text-slate-300 border-bt-border hover:border-slate-500'
                  }`}
                >
                  Scale {s}
                </button>
              ))}
            </div>
          </div>

          <div className="flex flex-col justify-center">
            <span className="text-slate-400 block text-[10px] uppercase font-bold">
              Бюджет репутации
            </span>
            <span className="font-mono font-bold text-sm text-bt-green flex items-center gap-1 mt-0.5">
              <ShieldCheck className="w-4 h-4 shrink-0" /> {balance.requiredReputation} / {balance.maxUsableReputation} pts
            </span>
            <span className="text-[10px] text-slate-500">
              Всего у отряда: {userReputation} pts (не сгорают)
            </span>
          </div>

          <div className="flex flex-col justify-center">
            <span className="text-slate-400 block text-[10px] uppercase font-bold">
              Обмен шагами (2:1)
            </span>
            <span className="font-mono font-bold text-sm text-bt-amber mt-0.5">
              -{balance.sacrificedSteps} вниз → +{balance.bonusFromSacrifice} шаг
            </span>
            <span className="text-[10px] text-slate-500">
              Макс. повышение: +{scale} шаг на пункт
            </span>
          </div>
        </div>

        {(errorMessage || !balance.isValid) && (
          <div className="bg-red-950/70 border border-bt-red/60 text-red-200 p-3 rounded text-xs flex items-center gap-2 text-left">
            <AlertTriangle className="w-4 h-4 flex-shrink-0 text-bt-red" />
            <span>
              {errorMessage ||
                (balance.exceedsMaxIncrease
                  ? `Нарушено правило Maximum Term Increase: нельзя повысить один параметр более чем на +${scale} шаг(а).`
                  : `Недостаточно репутации: требуется ${balance.requiredReputation} pts, доступно для Scale ${scale}: ${balance.maxUsableReputation} pts.`)}
            </span>
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-3">
          {/* 1. Base Pay */}
          <div className="flex items-center justify-between gap-3 bg-slate-900/80 border border-bt-border/60 rounded-lg px-4 py-2.5 text-left">
            <div className="min-w-0 flex-1 space-y-1">
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-xs font-bold text-white uppercase">Base Pay (Базовая оплата)</span>
                {isLocked('base_pay') && (
                  <span className="text-[10px] text-bt-red flex items-center gap-0.5 font-mono">
                    <Lock className="w-3 h-3" /> Nonnegotiable
                  </span>
                )}
                {renderStepDelta(contract.terms.base_pay_step, terms.base_pay_step)}
              </div>
              <div className="text-[11px] font-mono text-slate-400">
                Шаг {terms.base_pay_step} → <strong className="text-bt-amber">{terms.base_payment_percent}%</strong> ({monthlyBasePayPreview} SP / мес)
              </div>
            </div>
            <div className="flex items-center gap-1.5 shrink-0">
              <button
                type="button"
                disabled={isLocked('base_pay') || !prevBasePay}
                onClick={() => {
                  if (prevBasePay) {
                    setTerms({ ...terms, base_pay_step: prevBasePay.step, base_payment_percent: prevBasePay.value });
                  }
                }}
                className="p-1.5 bg-slate-800 hover:bg-slate-700 border border-bt-border rounded disabled:opacity-30 disabled:cursor-not-allowed"
              >
                <ArrowDown className="w-4 h-4 text-slate-300" />
              </button>
              <button
                type="button"
                disabled={isLocked('base_pay') || !nextBasePay}
                onClick={() => {
                  if (nextBasePay) {
                    setTerms({ ...terms, base_pay_step: nextBasePay.step, base_payment_percent: nextBasePay.value });
                  }
                }}
                className="p-1.5 bg-slate-800 hover:bg-slate-700 border border-bt-border rounded disabled:opacity-30 disabled:cursor-not-allowed"
              >
                <ArrowUp className="w-4 h-4 text-bt-amber" />
              </button>
            </div>
          </div>

          {/* 2. Command Rights */}
          <div className="flex items-center justify-between gap-3 bg-slate-900/80 border border-bt-border/60 rounded-lg px-4 py-2.5 text-left">
            <div className="min-w-0 flex-1 space-y-1">
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-xs font-bold text-white uppercase">Command Rights (Командование)</span>
                {isLocked('command_rights') && (
                  <span className="text-[10px] text-bt-red flex items-center gap-0.5 font-mono">
                    <Lock className="w-3 h-3" /> Nonnegotiable
                  </span>
                )}
                {renderStepDelta(contract.terms.command_rights_step, terms.command_rights_step)}
              </div>
              <div className="text-[11px] font-mono text-slate-400">
                Шаг {terms.command_rights_step} → <strong className="text-white">{terms.command_rights}</strong>
              </div>
            </div>
            <div className="flex items-center gap-1.5 shrink-0">
              <button
                type="button"
                disabled={isLocked('command_rights') || !prevCommand}
                onClick={() => {
                  if (prevCommand) {
                    setTerms({ ...terms, command_rights_step: prevCommand.step, command_rights: prevCommand.value });
                  }
                }}
                className="p-1.5 bg-slate-800 hover:bg-slate-700 border border-bt-border rounded disabled:opacity-30 disabled:cursor-not-allowed"
              >
                <ArrowDown className="w-4 h-4 text-slate-300" />
              </button>
              <button
                type="button"
                disabled={isLocked('command_rights') || !nextCommand}
                onClick={() => {
                  if (nextCommand) {
                    setTerms({ ...terms, command_rights_step: nextCommand.step, command_rights: nextCommand.value });
                  }
                }}
                className="p-1.5 bg-slate-800 hover:bg-slate-700 border border-bt-border rounded disabled:opacity-30 disabled:cursor-not-allowed"
              >
                <ArrowUp className="w-4 h-4 text-bt-amber" />
              </button>
            </div>
          </div>

          {/* 3. Salvage Rights */}
          <div className="flex items-center justify-between gap-3 bg-slate-900/80 border border-bt-border/60 rounded-lg px-4 py-2.5 text-left">
            <div className="min-w-0 flex-1 space-y-1">
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-xs font-bold text-white uppercase">Salvage Rights (Трофеи)</span>
                {isLocked('salvage_rights') && (
                  <span className="text-[10px] text-bt-red flex items-center gap-0.5 font-mono">
                    <Lock className="w-3 h-3" /> Nonnegotiable
                  </span>
                )}
                {renderStepDelta(contract.terms.salvage_rights_step, terms.salvage_rights_step)}
              </div>
              <div className="text-[11px] font-mono text-slate-400">
                Шаг {terms.salvage_rights_step} → <strong className="text-white">{terms.salvage_rights} ({terms.salvage_rights_percent}%)</strong>
              </div>
            </div>
            <div className="flex items-center gap-1.5 shrink-0">
              <button
                type="button"
                disabled={isLocked('salvage_rights') || !prevSalvage}
                onClick={() => {
                  if (prevSalvage) {
                    setTerms({
                      ...terms,
                      salvage_rights_step: prevSalvage.step,
                      salvage_rights: prevSalvage.value,
                      salvage_rights_percent: prevSalvage.percent ?? 0,
                    });
                  }
                }}
                className="p-1.5 bg-slate-800 hover:bg-slate-700 border border-bt-border rounded disabled:opacity-30 disabled:cursor-not-allowed"
              >
                <ArrowDown className="w-4 h-4 text-slate-300" />
              </button>
              <button
                type="button"
                disabled={isLocked('salvage_rights') || !nextSalvage}
                onClick={() => {
                  if (nextSalvage) {
                    setTerms({
                      ...terms,
                      salvage_rights_step: nextSalvage.step,
                      salvage_rights: nextSalvage.value,
                      salvage_rights_percent: nextSalvage.percent ?? 0,
                    });
                  }
                }}
                className="p-1.5 bg-slate-800 hover:bg-slate-700 border border-bt-border rounded disabled:opacity-30 disabled:cursor-not-allowed"
              >
                <ArrowUp className="w-4 h-4 text-bt-amber" />
              </button>
            </div>
          </div>

          {/* 4. Support Rights */}
          <div className="flex items-center justify-between gap-3 bg-slate-900/80 border border-bt-border/60 rounded-lg px-4 py-2.5 text-left">
            <div className="min-w-0 flex-1 space-y-1">
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-xs font-bold text-white uppercase">Support Rights (Компенсация)</span>
                {isLocked('support_rights') && (
                  <span className="text-[10px] text-bt-red flex items-center gap-0.5 font-mono">
                    <Lock className="w-3 h-3" /> Nonnegotiable
                  </span>
                )}
                {renderStepDelta(contract.terms.support_rights_step, terms.support_rights_step)}
              </div>
              <div className="text-[11px] font-mono text-slate-400">
                Шаг {terms.support_rights_step} → <strong className="text-white">{terms.support_rights} ({terms.support_rights_percent}%)</strong>
              </div>
            </div>
            <div className="flex items-center gap-1.5 shrink-0">
              <button
                type="button"
                disabled={isLocked('support_rights') || !prevSupport}
                onClick={() => {
                  if (prevSupport) {
                    setTerms({
                      ...terms,
                      support_rights_step: prevSupport.step,
                      support_rights: prevSupport.value,
                      support_rights_percent: prevSupport.percent ?? 0,
                    });
                  }
                }}
                className="p-1.5 bg-slate-800 hover:bg-slate-700 border border-bt-border rounded disabled:opacity-30 disabled:cursor-not-allowed"
              >
                <ArrowDown className="w-4 h-4 text-slate-300" />
              </button>
              <button
                type="button"
                disabled={isLocked('support_rights') || !nextSupport}
                onClick={() => {
                  if (nextSupport) {
                    setTerms({
                      ...terms,
                      support_rights_step: nextSupport.step,
                      support_rights: nextSupport.value,
                      support_rights_percent: nextSupport.percent ?? 0,
                    });
                  }
                }}
                className="p-1.5 bg-slate-800 hover:bg-slate-700 border border-bt-border rounded disabled:opacity-30 disabled:cursor-not-allowed"
              >
                <ArrowUp className="w-4 h-4 text-bt-amber" />
              </button>
            </div>
          </div>

          {/* 5. Transportation */}
          <div className="flex items-center justify-between gap-3 bg-slate-900/80 border border-bt-border/60 rounded-lg px-4 py-2.5 text-left">
            <div className="min-w-0 flex-1 space-y-1">
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-xs font-bold text-white uppercase">Transportation (Перевозка)</span>
                {isLocked('transport') && (
                  <span className="text-[10px] text-bt-red flex items-center gap-0.5 font-mono">
                    <Lock className="w-3 h-3" /> Nonnegotiable
                  </span>
                )}
                {renderStepDelta(contract.terms.transport_step, terms.transport_step)}
              </div>
              <div className="text-[11px] font-mono text-slate-400">
                Шаг {terms.transport_step} → <strong className="text-white">{terms.transport_coverage_percent}%</strong>
              </div>
            </div>
            <div className="flex items-center gap-1.5 shrink-0">
              <button
                type="button"
                disabled={isLocked('transport') || !prevTransport}
                onClick={() => {
                  if (prevTransport) {
                    setTerms({ ...terms, transport_step: prevTransport.step, transport_coverage_percent: prevTransport.value });
                  }
                }}
                className="p-1.5 bg-slate-800 hover:bg-slate-700 border border-bt-border rounded disabled:opacity-30 disabled:cursor-not-allowed"
              >
                <ArrowDown className="w-4 h-4 text-slate-300" />
              </button>
              <button
                type="button"
                disabled={isLocked('transport') || !nextTransport}
                onClick={() => {
                  if (nextTransport) {
                    setTerms({ ...terms, transport_step: nextTransport.step, transport_coverage_percent: nextTransport.value });
                  }
                }}
                className="p-1.5 bg-slate-800 hover:bg-slate-700 border border-bt-border rounded disabled:opacity-30 disabled:cursor-not-allowed"
              >
                <ArrowUp className="w-4 h-4 text-bt-amber" />
              </button>
            </div>
          </div>

          <div className="flex justify-end gap-3 pt-4 border-t border-bt-border">
            <button
              type="button"
              onClick={onClose}
              className="px-4 py-2 bg-slate-800 hover:bg-slate-700 text-slate-300 font-bold text-xs rounded transition-colors"
            >
              Отмена
            </button>
            <button
              type="submit"
              disabled={isPending || !balance.isValid}
              className="px-5 py-2 bg-bt-amber hover:bg-amber-600 text-slate-950 font-bold text-xs rounded transition-colors disabled:opacity-40"
            >
              {isPending ? 'Согласование...' : 'Утвердить условия'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};