import React, { useEffect, useState } from 'react';
import { useParams, Link } from 'react-router-dom';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import {
  contractsApi,
  forcesApi,
  logisticsApi,
  pilotsApi,
  tracksApi,
} from '../../api/services';
import {
  UnitStatus,
  WeightClass,
  type MechUnit,
  type PilotType,
} from '../../types';
import { MechStatusBadge } from '../../components/domain/MechStatusBadge';
import {
  ChevronLeft,
  Shield,
  Coins,
  Wrench,
  HeartPulse,
  UserPlus,
  Plane,
  CalendarCheck,
  Swords,
  Package,
  ScrollText,
  Sparkles,
  Skull,
  Flag,
  AlertOctagon,
} from 'lucide-react';

function getErrorMessage(err: unknown, fallback: string): string {
  const detail = (err as any)?.response?.data?.detail;
  if (typeof detail === 'string') return detail;
  if (detail && typeof detail === 'object' && 'message' in detail) {
    return String(detail.message);
  }
  return fallback;
}

function calcRepairPreview(
  unit: MechUnit,
  supportRights: string,
  supportPercent: number,
  availableExchangeSp: number
): { baseCost: number; covered: number; fromExchange: number; playerPays: number } {
  if (unit.status === UnitStatus.OPERATIONAL || unit.status === UnitStatus.TRULY_DESTROYED) {
    return { baseCost: 0, covered: 0, fromExchange: 0, playerPays: 0 };
  }
  let base = 0;
  if (unit.status === UnitStatus.ARMOR_DAMAGE) base = Math.ceil(unit.tonnage / 2);
  else if (unit.status === UnitStatus.STRUCTURE_DAMAGE) base = unit.tonnage * 2;
  else if (unit.status === UnitStatus.CRIPPLED) base = unit.tonnage * 3;
  else if (unit.status === UnitStatus.DESTROYED) base = unit.tonnage * 5;

  if (unit.is_clan_tech) base = Math.ceil(base * 1.5);

  let covered = 0;
  if (supportRights === 'Battle' || (supportRights === 'Straight' && supportPercent >= 100)) {
    covered = base;
  } else if (supportRights === 'Straight' && supportPercent > 0) {
    covered = Math.floor((base * supportPercent) / 100);
  }
  const afterEmployer = Math.max(0, base - covered);
  const fromExchange = Math.min(availableExchangeSp, afterEmployer);
  const playerPays = Math.max(0, afterEmployer - fromExchange);
  return { baseCost: base, covered, fromExchange, playerPays };
}

export const ActiveContractPage: React.FC = () => {
  const { forceId } = useParams<{ forceId: string }>();
  const queryClient = useQueryClient();

  const [activeSection, setActiveSection] = useState<'track' | 'repair' | 'salvage' | 'medical'>('track');

  // Состояние формы трека
  const [trackId, setTrackId] = useState('track-01');
  const [earnedSp, setEarnedSp] = useState(500);
  const [unitStatuses, setUnitStatuses] = useState<Record<string, UnitStatus>>({});
  const [pilotWounds, setPilotWounds] = useState<Record<string, number>>({});
  const [pilotSurvived, setPilotSurvived] = useState<Record<string, boolean>>({});
  const [pilotXpAlloc, setPilotXpAlloc] = useState<Record<string, number>>({});
  const [mvpPilotId, setMvpPilotId] = useState<string | null>(null);

  // Состояние формы трофеев
  const [salvageChassis, setSalvageChassis] = useState('Griffin');
  const [salvageModel, setSalvageModel] = useState('GRF-1N');
  const [salvageTonnage, setSalvageTonnage] = useState(55);
  const [salvageWeight, setSalvageWeight] = useState<WeightClass>('Medium');
  const [salvageBv2, setSalvageBv2] = useState(1272);
  const [salvageAction, setSalvageAction] = useState<'SELL_FOR_SP' | 'BUY_TO_FORCE'>('SELL_FOR_SP');

  // Состояние формы найма пилота
  const [hireName, setHireName] = useState('');
  const [hireType, setHireType] = useState<PilotType>('NAMED_PILOT');
  const [hireGunnery, setHireGunnery] = useState(4);
  const [hirePiloting, setHirePiloting] = useState(5);

  // Состояние формы завершения контракта
  const [showCompleteForm, setShowCompleteForm] = useState(false);
  const [contractOutcome, setContractOutcome] = useState<'VICTORY' | 'DEFEAT'>('VICTORY');

  const { data: force } = useQuery({
    queryKey: ['force', forceId],
    queryFn: () => forcesApi.getForce(forceId!),
    enabled: !!forceId,
  });

  const { data: contract, isLoading } = useQuery({
    queryKey: ['active-contract', forceId],
    queryFn: () => contractsApi.getActiveContract(forceId!),
    enabled: !!forceId,
  });

  useEffect(() => {
    if (contract) {
      const nextNum = contract.tracks_completed + 1;
      setTrackId(`track-${String(nextNum).padStart(2, '0')}`);
    }
  }, [contract?.id, contract?.tracks_completed]);

  const { data: logs = [] } = useQuery({
    queryKey: ['track-logs', forceId, contract?.id],
    queryFn: () => tracksApi.getLogs(forceId!, contract?.id ? { contract_id: contract.id } : undefined),
    enabled: !!forceId,
  });

  const invalidateAll = () => {
    queryClient.invalidateQueries({ queryKey: ['force', forceId] });
    queryClient.invalidateQueries({ queryKey: ['active-contract', forceId] });
    queryClient.invalidateQueries({ queryKey: ['track-logs', forceId] });
    queryClient.invalidateQueries({ queryKey: ['contracts'] });
  };

  const payTransportMutation = useMutation({
    mutationFn: (roundTrip: boolean) => contractsApi.payTransport(contract!.id, forceId!, roundTrip),
    onSuccess: invalidateAll,
    onError: (e) => alert(getErrorMessage(e, 'Ошибка оплаты перелёта')),
  });

  const collectPayMutation = useMutation({
    mutationFn: () => contractsApi.collectMonthlyPay(contract!.id, forceId!),
    onSuccess: invalidateAll,
    onError: (e) => alert(getErrorMessage(e, 'Ошибка выплаты Base Pay')),
  });

  const completeContractMutation = useMutation({
    mutationFn: () =>
      contractsApi.completeSignedContract(contract!.id, forceId!, {
        outcome: contractOutcome,
      }),
    onSuccess: () => {
      setShowCompleteForm(false);
      invalidateAll();
    },
    onError: (e) => alert(getErrorMessage(e, 'Ошибка завершения контракта')),
  });

  const breachContractMutation = useMutation({
    mutationFn: () => contractsApi.breachContract(contract!.id, forceId!),
    onSuccess: () => {
      setShowCompleteForm(false);
      invalidateAll();
    },
    onError: (e) => alert(getErrorMessage(e, 'Ошибка разрыва контракта')),
  });

  const repairMutation = useMutation({
    mutationFn: (unitId: string) => logisticsApi.repairUnit(forceId!, unitId),
    onSuccess: invalidateAll,
    onError: (e) => alert(getErrorMessage(e, 'Ошибка ремонта')),
  });

  const salvageMutation = useMutation({
    mutationFn: () =>
      logisticsApi.resolveSalvage(forceId!, [
        {
          chassis: salvageChassis,
          model: salvageModel,
          tonnage: salvageTonnage,
          weight_class: salvageWeight,
          bv2: salvageBv2,
          action: salvageAction,
        },
      ]),
    onSuccess: invalidateAll,
    onError: (e) => alert(getErrorMessage(e, 'Ошибка оформления трофея')),
  });

  const healMutation = useMutation({
    mutationFn: ({ pilotId, wounds }: { pilotId: string; wounds: number }) =>
      pilotsApi.healPilot(forceId!, pilotId, wounds),
    onSuccess: invalidateAll,
    onError: (e) => alert(getErrorMessage(e, 'Ошибка лечения пилота')),
  });

  const hireMutation = useMutation({
    mutationFn: () =>
      pilotsApi.hirePilot(forceId!, {
        name: hireName,
        pilot_type: hireType,
        gunnery: hireGunnery,
        piloting: hirePiloting,
      }),
    onSuccess: () => {
      setHireName('');
      invalidateAll();
    },
    onError: (e) => alert(getErrorMessage(e, 'Ошибка найма пилота')),
  });

  const scrapMutation = useMutation({
    mutationFn: (unitId: string) => logisticsApi.scrapUnit(forceId!, unitId),
    onSuccess: invalidateAll,
    onError: (e) => alert(getErrorMessage(e, 'Ошибка утилизации/продажи техники')),
  });

  const dismissPilotMutation = useMutation({
    mutationFn: (pilotId: string) => pilotsApi.dismissPilot(pilotId),
    onSuccess: invalidateAll,
    onError: (e) => alert(getErrorMessage(e, 'Ошибка увольнения пилота')),
  });

  const completeTrackMutation = useMutation({
    mutationFn: () => {
      const alivePilots = (force?.pilots || []).filter((p) => !p.is_dead);
      return tracksApi.completeTrack(trackId, forceId!, earnedSp, {
        contract_id: contract?.id ?? null,
        completed_objectives_ids: ['primary'],
        unit_outcomes: (force?.units || []).map((u) => ({
          unit_id: u.id,
          status: unitStatuses[u.id] ?? u.status,
        })),
        pilot_performances: alivePilots.map((p) => ({
          pilot_id: p.id,
          survived: pilotSurvived[p.id] ?? true,
          wounds_taken: pilotWounds[p.id] ?? 0,
          objectives_completed: 1,
          kills: 0,
          is_mvp: mvpPilotId === p.id,
          sp_allocated_to_xp: pilotXpAlloc[p.id] ?? 0,
        })),
      });
    },
    onSuccess: () => {
      setUnitStatuses({});
      setPilotWounds({});
      setPilotSurvived({});
      setPilotXpAlloc({});
      setMvpPilotId(null);
      invalidateAll();
    },
    onError: (e) => alert(getErrorMessage(e, 'Ошибка фиксации трека')),
  });

  if (isLoading || !force) {
    return <div className="min-h-screen bg-bt-bg text-bt-amber p-8 font-mono text-left">Загрузка терминала контракта...</div>;
  }

  if (!contract) {
    return (
      <div className="min-h-screen bg-bt-bg text-white p-8 flex flex-col items-center justify-center">
        <p className="text-slate-400 mb-4">У отряда нет подписанного активного контракта.</p>
        <Link to={`/forces/${forceId}/contracts`} className="bg-bt-amber text-slate-950 font-bold px-4 py-2 rounded text-xs">
          Перейти на доску контрактов
        </Link>
      </div>
    );
  }

  const monthlyBasePay = Math.round(500 * contract.scale * (contract.terms.base_payment_percent / 100));
  const singleTransitTotal = 250 * contract.scale;
  const singleTransitPlayerPays =
    singleTransitTotal - Math.floor((singleTransitTotal * contract.terms.transport_coverage_percent) / 100);
  const allTracksCompleted = contract.tracks_completed >= contract.intensity_tracks;

  return (
    <div className="min-h-screen bg-bt-bg text-white flex flex-col font-sans text-left">
      {/* Шапка */}
      <header className="bg-bt-card border-b border-bt-border px-6 py-4 flex flex-wrap justify-between items-center gap-4">
        <div className="flex items-center gap-3 min-w-0">
          <Link to={`/forces/${forceId}`} className="p-2 bg-slate-900 border border-bt-border rounded text-slate-400 hover:text-white shrink-0">
            <ChevronLeft className="w-5 h-5" />
          </Link>
          <Shield className="w-8 h-8 text-bt-amber shrink-0" />
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <h1 className="text-lg font-bold text-white">{contract.title}</h1>
              <span className="text-[10px] font-mono bg-bt-amber/20 border border-bt-amber/40 text-bt-amber px-2 py-0.5 rounded shrink-0">
                Scale {contract.scale}
              </span>
            </div>
            <p className="text-xs text-slate-400 mt-0.5">
              {contract.employer} • {contract.location_hot_spot} ({contract.primary_terrain}) • Треки: {contract.tracks_completed}/{contract.intensity_tracks} • Месяцы: {contract.months_paid}/{contract.length_months}
            </p>
          </div>
        </div>

        <div className="flex items-center gap-3 font-mono text-xs shrink-0">
          <div className="bg-slate-900 border border-bt-border px-3 py-2 rounded">
            <span className="text-slate-400 block text-[9px] uppercase font-sans">Warchest</span>
            <span className="text-bt-amber font-bold text-sm">{force.support_points} SP</span>
          </div>
          {force.restricted_repair_sp > 0 && (
            <div className="bg-emerald-950/60 border border-emerald-500/40 px-3 py-2 rounded">
              <span className="text-emerald-300 block text-[9px] uppercase font-sans">Exchange Repair SP</span>
              <span className="text-emerald-400 font-bold text-sm">{force.restricted_repair_sp} SP</span>
            </div>
          )}
        </div>
      </header>

      <main className="flex-1 p-6 max-w-7xl w-full mx-auto space-y-6">
        {/* Досье контракта: все 5 условий (вкл. Support Rights), Бриффинг и Спецправила */}
        <section className="bg-bt-card border border-bt-border rounded-xl p-5 space-y-4 text-left">
          <div className="grid grid-cols-2 sm:grid-cols-5 gap-2 bg-slate-900 p-3 rounded-lg border border-bt-border/60 text-center font-mono text-xs">
            <div>
              <span className="text-slate-500 block text-[9px] uppercase font-sans">Base Pay ({contract.terms.base_payment_percent}%)</span>
              <span className="text-bt-amber font-bold">{monthlyBasePay} SP / мес.</span>
            </div>
            <div>
              <span className="text-slate-500 block text-[9px] uppercase font-sans">Command Rights</span>
              <span className="text-white">{contract.terms.command_rights}</span>
            </div>
            <div>
              <span className="text-slate-500 block text-[9px] uppercase font-sans">Salvage Rights</span>
              <span className="text-white">{contract.terms.salvage_rights} ({contract.terms.salvage_rights_percent}%)</span>
            </div>
            <div>
              <span className="text-slate-500 block text-[9px] uppercase font-sans">Support Rights</span>
              <span className="text-emerald-300 font-bold">{contract.terms.support_rights} {contract.terms.support_rights_percent}%</span>
            </div>
            <div className="col-span-2 sm:col-span-1">
              <span className="text-slate-500 block text-[9px] uppercase font-sans">Transport Coverage</span>
              <span className="text-white">{contract.terms.transport_coverage_percent}%</span>
            </div>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <div className="bg-slate-900/60 border-l-2 border-bt-amber p-3 rounded-r text-xs text-slate-300 text-left">
              <div className="text-[10px] uppercase font-bold text-bt-amber mb-1 flex items-center gap-1">
                <ScrollText className="w-3.5 h-3.5" /> Mission Briefing
              </div>
              <p className="leading-relaxed">{contract.briefing || 'Бриффинг не указан.'}</p>
            </div>

            <div className="bg-slate-900/60 border border-bt-border/50 p-3 rounded text-xs text-slate-300 space-y-1 text-left">
              <div className="text-[10px] uppercase font-bold text-bt-amber mb-1 flex items-center gap-1">
                <Sparkles className="w-3.5 h-3.5" /> Special Rules
              </div>
              {contract.special_rules && Object.keys(contract.special_rules).length > 0 ? (
                Object.entries(contract.special_rules).map(([k, v]) => (
                  <div key={k} className="leading-relaxed">
                    <strong className="text-slate-200 uppercase">{k}: </strong>
                    <span>{String(v)}</span>
                  </div>
                ))
              ) : (
                <span className="text-slate-500">Особых правил нет.</span>
              )}
            </div>
          </div>

          {/* Панель операций контракта */}
          <div className="pt-4 border-t border-bt-border/60 flex flex-col xl:flex-row xl:items-center xl:justify-between gap-3">
            {/* Левая группа: Перелёт и ежемесячные выплаты */}
            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                onClick={() => payTransportMutation.mutate(false)}
                disabled={contract.transport_paid || payTransportMutation.isPending}
                className="inline-flex items-center gap-1.5 bg-slate-800 hover:bg-slate-700 border border-bt-border px-3 py-2 rounded-lg text-xs font-bold transition-colors disabled:opacity-40"
              >
                <Plane className="w-4 h-4 text-bt-amber shrink-0" />
                <span>
                  {contract.transport_paid
                    ? 'Перелёт оплачен'
                    : `Перелёт 1 стор. (${singleTransitPlayerPays} SP)`}
                </span>
              </button>

              {!contract.transport_paid && (
                <button
                  type="button"
                  onClick={() => payTransportMutation.mutate(true)}
                  disabled={payTransportMutation.isPending}
                  className="inline-flex items-center gap-1.5 bg-slate-800 hover:bg-slate-700 border border-bt-border px-3 py-2 rounded-lg text-xs font-bold transition-colors disabled:opacity-40"
                >
                  <Plane className="w-4 h-4 text-bt-amber shrink-0" />
                  <span>{`Туда-обратно (${singleTransitPlayerPays * 2} SP)`}</span>
                </button>
              )}

              <button
                type="button"
                onClick={() => collectPayMutation.mutate()}
                disabled={contract.months_paid >= contract.length_months || collectPayMutation.isPending}
                className="inline-flex items-center gap-1.5 bg-emerald-950/80 hover:bg-emerald-900 border border-emerald-500/40 text-emerald-200 px-3 py-2 rounded-lg text-xs font-bold transition-colors disabled:opacity-40"
              >
                <CalendarCheck className="w-4 h-4 text-emerald-400 shrink-0" />
                <span>
                  Base Pay (мес. {Math.min(contract.months_paid + 1, contract.length_months)}/{contract.length_months}):{' '}
                  <strong className="font-mono text-emerald-300">+{monthlyBasePay} SP</strong>
                </span>
              </button>
            </div>

            {/* Правая группа: Разрыв и завершение контракта */}
            <div className="flex flex-wrap items-center gap-2 xl:border-l xl:border-bt-border/60 xl:pl-3">
              <button
                type="button"
                onClick={() => {
                  if (
                    window.confirm(
                      'Вы уверены, что хотите досрочно разорвать контракт? Отряд потеряет 3 очка репутации (-3 Rep), а неиспользованные Exchange Repair SP сгорят.'
                    )
                  ) {
                    breachContractMutation.mutate();
                  }
                }}
                disabled={breachContractMutation.isPending}
                className="inline-flex items-center gap-1.5 bg-rose-950/70 hover:bg-rose-900/90 border border-rose-500/40 text-rose-200 px-3 py-2 rounded-lg text-xs font-bold transition-colors disabled:opacity-40"
              >
                <AlertOctagon className="w-4 h-4 text-rose-400 shrink-0" />
                <span>{breachContractMutation.isPending ? 'Разрыв...' : 'Разорвать (-3 Rep)'}</span>
              </button>

              <button
                type="button"
                onClick={() => setShowCompleteForm((prev) => !prev)}
                disabled={!allTracksCompleted}
                title={
                  allTracksCompleted
                    ? 'Закрыть выполненный контракт'
                    : `Пройдите все треки (${contract.tracks_completed}/${contract.intensity_tracks}) для завершения`
                }
                className="inline-flex items-center gap-1.5 bg-amber-950/70 hover:bg-amber-900/90 border border-bt-amber/50 text-bt-amber px-3 py-2 rounded-lg text-xs font-bold transition-colors disabled:opacity-40"
              >
                <Flag className="w-4 h-4 shrink-0" />
                <span>Завершить контракт</span>
              </button>
            </div>
          </div>

          {showCompleteForm && (
            <div className="bg-slate-900/90 border border-bt-amber/40 rounded-lg p-4 flex flex-wrap items-center justify-between gap-4 text-xs">
              <div className="flex flex-wrap items-center gap-3">
                <label className="text-[11px] uppercase font-bold text-slate-400">
                  Исход контракта:
                </label>
                <select
                  value={contractOutcome}
                  onChange={(e) => setContractOutcome(e.target.value as 'VICTORY' | 'DEFEAT')}
                  className="bg-slate-950 border border-bt-border rounded px-3 py-1.5 text-white focus:outline-none focus:border-bt-amber"
                >
                  <option value="VICTORY">Victory (Победа, +1 Rep)</option>
                  <option value="DEFEAT">Defeat (Поражение, 0 Rep)</option>
                </select>
              </div>

              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => setShowCompleteForm(false)}
                  className="px-3 py-1.5 bg-slate-800 hover:bg-slate-700 text-slate-300 font-bold rounded"
                >
                  Отмена
                </button>
                <button
                  type="button"
                  onClick={() => completeContractMutation.mutate()}
                  disabled={completeContractMutation.isPending}
                  className="bg-bt-amber hover:bg-amber-600 text-slate-950 font-bold px-4 py-1.5 rounded"
                >
                  {completeContractMutation.isPending ? 'Закрытие...' : 'Подтвердить закрытие'}
                </button>
              </div>
            </div>
          )}
        </section>

        {/* Навигация по операциям контракта */}
        <div className="flex flex-wrap gap-2 border-b border-bt-border pb-2">
          <button
            type="button"
            onClick={() => setActiveSection('track')}
            className={`px-4 py-2 rounded text-xs font-bold flex items-center gap-1.5 ${
              activeSection === 'track' ? 'bg-bt-amber text-slate-950' : 'bg-bt-card text-slate-300 border border-bt-border'
            }`}
          >
            <Swords className="w-4 h-4" /> Итоги боевого трека
          </button>
          <button
            type="button"
            onClick={() => setActiveSection('repair')}
            className={`px-4 py-2 rounded text-xs font-bold flex items-center gap-1.5 ${
              activeSection === 'repair' ? 'bg-bt-amber text-slate-950' : 'bg-bt-card text-slate-300 border border-bt-border'
            }`}
          >
            <Wrench className="w-4 h-4" /> Ремонт техники ({force.units.length})
          </button>
          <button
            type="button"
            onClick={() => setActiveSection('salvage')}
            className={`px-4 py-2 rounded text-xs font-bold flex items-center gap-1.5 ${
              activeSection === 'salvage' ? 'bg-bt-amber text-slate-950' : 'bg-bt-card text-slate-300 border border-bt-border'
            }`}
          >
            <Package className="w-4 h-4" /> Трофеи / Exchange
          </button>
          <button
            type="button"
            onClick={() => setActiveSection('medical')}
            className={`px-4 py-2 rounded text-xs font-bold flex items-center gap-1.5 ${
              activeSection === 'medical' ? 'bg-bt-amber text-slate-950' : 'bg-bt-card text-slate-300 border border-bt-border'
            }`}
          >
            <HeartPulse className="w-4 h-4" /> Медблок и Найм пилотов
          </button>
        </div>

        {/* Раздел 1: Итоги боевого трека */}
        {activeSection === 'track' && (
          <section className="bg-bt-card border border-bt-border rounded-xl p-5 space-y-4 text-left">
            <h2 className="text-sm font-bold uppercase text-bt-amber">Фиксация результатов боя</h2>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <label className="block text-[11px] text-slate-400 uppercase font-bold mb-1">Код трека</label>
                <input
                  value={trackId}
                  onChange={(e) => setTrackId(e.target.value)}
                  className="w-full bg-slate-900 border border-bt-border rounded px-3 py-2 text-xs text-white"
                />
              </div>
              <div>
                <label className="block text-[11px] text-slate-400 uppercase font-bold mb-1">Combat Pay (SP)</label>
                <input
                  type="number"
                  value={earnedSp}
                  onChange={(e) => setEarnedSp(Number(e.target.value))}
                  className="w-full bg-slate-900 border border-bt-border rounded px-3 py-2 text-xs text-white font-mono"
                />
              </div>
            </div>

            {/* Состояния техники после боя */}
            <div className="space-y-2">
              <h3 className="text-xs font-bold uppercase text-slate-300">Состояние техники после боя</h3>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                {force.units.map((u) => (
                  <div key={u.id} className="bg-slate-900/80 border border-bt-border/60 p-3 rounded flex items-center justify-between gap-2 text-left">
                    <div className="min-w-0">
                      <div className="text-xs font-bold text-white truncate">{u.chassis} {u.model}</div>
                      <div className="text-[10px] text-slate-400 font-mono">{u.tonnage}t • BV2 {u.bv2}</div>
                    </div>
                    <select
                      value={unitStatuses[u.id] ?? u.status}
                      onChange={(e) =>
                        setUnitStatuses((prev) => ({ ...prev, [u.id]: e.target.value as UnitStatus }))
                      }
                      className="bg-slate-950 border border-bt-border rounded px-2.5 py-1.5 text-xs text-white shrink-0"
                    >
                      {Object.values(UnitStatus).map((st) => (
                        <option key={st} value={st}>{st}</option>
                      ))}
                    </select>
                  </div>
                ))}
              </div>
            </div>

            {/* Раны, гибель и XP пилотов */}
            <div className="space-y-2">
              <h3 className="text-xs font-bold uppercase text-slate-300">Пилоты: раны, гибель и перевод SP в XP</h3>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                {force.pilots.filter((p) => !p.is_dead).map((p) => {
                  const survived = pilotSurvived[p.id] ?? true;
                  return (
                    <div key={p.id} className="bg-slate-900/80 border border-bt-border/60 p-3 rounded space-y-2 text-xs text-left">
                      <div className="flex flex-wrap justify-between items-center gap-2">
                        <span className="font-bold text-white">{p.name} (Раны: {p.wounds}/6)</span>
                        <div className="flex items-center gap-3">
                          <label className="flex items-center gap-1.5 text-bt-amber cursor-pointer">
                            <input
                              type="checkbox"
                              checked={mvpPilotId === p.id}
                              onChange={(e) => setMvpPilotId(e.target.checked ? p.id : null)}
                            />
                            MVP (+20 XP)
                          </label>
                          <label className="flex items-center gap-1.5 text-slate-300 cursor-pointer">
                            <input
                              type="checkbox"
                              checked={survived}
                              onChange={(e) =>
                                setPilotSurvived((prev) => ({ ...prev, [p.id]: e.target.checked }))
                              }
                            />
                            Выжил
                          </label>
                        </div>
                      </div>
                      <div className="grid grid-cols-2 gap-2">
                        <div>
                          <span className="text-[10px] text-slate-400 block mb-0.5">Новых ран (0–6)</span>
                          <input
                            type="number"
                            min={0}
                            max={6}
                            value={pilotWounds[p.id] ?? 0}
                            onChange={(e) =>
                              setPilotWounds((prev) => ({ ...prev, [p.id]: Number(e.target.value) }))
                            }
                            className="w-full bg-slate-950 border border-bt-border rounded px-2 py-1 text-xs font-mono"
                          />
                        </div>
                        <div>
                          <span className="text-[10px] text-slate-400 block mb-0.5">SP → XP (макс. 100)</span>
                          <input
                            type="number"
                            min={0}
                            max={100}
                            value={pilotXpAlloc[p.id] ?? 0}
                            onChange={(e) =>
                              setPilotXpAlloc((prev) => ({ ...prev, [p.id]: Number(e.target.value) }))
                            }
                            className="w-full bg-slate-950 border border-bt-border rounded px-2 py-1 text-xs font-mono"
                          />
                        </div>
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>

            <button
              type="button"
              onClick={() => completeTrackMutation.mutate()}
              disabled={completeTrackMutation.isPending}
              className="bg-bt-amber hover:bg-amber-600 text-slate-950 font-bold px-5 py-2.5 rounded text-xs"
            >
              Зафиксировать итоги трека
            </button>
          </section>
        )}

        {/* Раздел 2: Ремонт техники */}
        {activeSection === 'repair' && (
          <section className="bg-bt-card border border-bt-border rounded-xl p-5 space-y-3 text-left">
            <h2 className="text-sm font-bold uppercase text-bt-amber">
              Ремонтный цех (Покрытие по контракту: {contract.terms.support_rights} {contract.terms.support_rights_percent}%)
            </h2>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {force.units.map((u) => {
                const canRepair =
                  u.status !== UnitStatus.OPERATIONAL && u.status !== UnitStatus.TRULY_DESTROYED;
                const preview = calcRepairPreview(
                  u,
                  contract.terms.support_rights,
                  contract.terms.support_rights_percent,
                  force.restricted_repair_sp
                );
                const scrapValue = u.status === UnitStatus.TRULY_DESTROYED ? 0 : Math.floor(u.bv2 / 2);
                return (
                  <div key={u.id} className="bg-slate-900/80 border border-bt-border p-4 rounded-lg flex flex-col justify-between gap-3 text-left">
                    <div className="flex justify-between items-start gap-2">
                      <div>
                        <div className="font-bold text-white text-sm">{u.chassis} {u.model}</div>
                        <div className="text-xs text-slate-400 font-mono">
                          {u.tonnage} т • BV2 {u.bv2} {u.is_clan_tech ? '• Clan/Mixed (×1.5)' : ''}
                        </div>
                      </div>
                      <MechStatusBadge status={u.status} />
                    </div>

                    <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-bt-border/50 text-xs">
                      {canRepair ? (
                        <span className="font-mono text-slate-300">
                          Смета: {preview.baseCost} SP | Наниматель: {preview.covered} SP | К оплате:{' '}
                          <strong className="text-bt-amber">{preview.playerPays} SP</strong>
                        </span>
                      ) : (
                        <span className="text-slate-500">
                          {u.status === UnitStatus.TRULY_DESTROYED
                            ? 'Полностью уничтожен (не подлежит ремонту).'
                            : 'Ремонт не требуется.'}
                        </span>
                      )}

                      <div className="flex items-center gap-2 shrink-0 ml-auto">
                        {canRepair && (
                          <button
                            type="button"
                            onClick={() => repairMutation.mutate(u.id)}
                            disabled={repairMutation.isPending}
                            className="bg-bt-amber hover:bg-amber-600 text-slate-950 font-bold px-3 py-1.5 rounded text-xs"
                          >
                            Отремонтировать
                          </button>
                        )}

                        <button
                          type="button"
                          onClick={() => {
                            const msg =
                              u.status === UnitStatus.TRULY_DESTROYED
                                ? `Списать в утиль полностью уничтоженный ${u.chassis} ${u.model} (0 SP)?`
                                : `Продать / разобрать ${u.chassis} ${u.model} за +${scrapValue} SP?`;
                            if (window.confirm(msg)) {
                              scrapMutation.mutate(u.id);
                            }
                          }}
                          disabled={scrapMutation.isPending}
                          className="bg-rose-950/70 hover:bg-rose-900 border border-rose-500/40 text-rose-200 font-bold px-3 py-1.5 rounded text-xs"
                        >
                          {u.status === UnitStatus.TRULY_DESTROYED ? 'В утиль (0 SP)' : `Продать (+${scrapValue} SP)`}
                        </button>
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          </section>
        )}

        {/* Раздел 3: Трофеи (Salvage / Exchange) */}
        {activeSection === 'salvage' && (
          <section className="bg-bt-card border border-bt-border rounded-xl p-5 space-y-4 text-left">
            <h2 className="text-sm font-bold uppercase text-bt-amber">
              Оформление трофеев (Права: {contract.terms.salvage_rights} {contract.terms.salvage_rights_percent}%)
            </h2>
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-6 gap-3 text-xs">
              <div>
                <label className="block text-[10px] uppercase font-bold text-slate-400 mb-1">Шасси</label>
                <input
                  placeholder="Griffin"
                  value={salvageChassis}
                  onChange={(e) => setSalvageChassis(e.target.value)}
                  className="w-full bg-slate-900 border border-bt-border rounded px-3 py-2 text-white"
                />
              </div>
              <div>
                <label className="block text-[10px] uppercase font-bold text-slate-400 mb-1">Модель</label>
                <input
                  placeholder="GRF-1N"
                  value={salvageModel}
                  onChange={(e) => setSalvageModel(e.target.value)}
                  className="w-full bg-slate-900 border border-bt-border rounded px-3 py-2 text-white"
                />
              </div>
              <div>
                <label className="block text-[10px] uppercase font-bold text-slate-400 mb-1">Тоннаж (т)</label>
                <input
                  type="number"
                  value={salvageTonnage}
                  onChange={(e) => setSalvageTonnage(Number(e.target.value))}
                  className="w-full bg-slate-900 border border-bt-border rounded px-3 py-2 text-white font-mono"
                />
              </div>
              <div>
                <label className="block text-[10px] uppercase font-bold text-slate-400 mb-1">Класс</label>
                <select
                  value={salvageWeight}
                  onChange={(e) => setSalvageWeight(e.target.value as WeightClass)}
                  className="w-full bg-slate-900 border border-bt-border rounded px-3 py-2 text-white"
                >
                  <option value="Light">Light</option>
                  <option value="Medium">Medium</option>
                  <option value="Heavy">Heavy</option>
                  <option value="Assault">Assault</option>
                </select>
              </div>
              <div>
                <label className="block text-[10px] uppercase font-bold text-slate-400 mb-1">BV2</label>
                <input
                  type="number"
                  value={salvageBv2}
                  onChange={(e) => setSalvageBv2(Number(e.target.value))}
                  className="w-full bg-slate-900 border border-bt-border rounded px-3 py-2 text-white font-mono"
                />
              </div>
              <div>
                <label className="block text-[10px] uppercase font-bold text-slate-400 mb-1">Решение</label>
                <select
                  value={salvageAction}
                  onChange={(e) => setSalvageAction(e.target.value as 'SELL_FOR_SP' | 'BUY_TO_FORCE')}
                  className="w-full bg-slate-900 border border-bt-border rounded px-3 py-2 text-white"
                >
                  <option value="SELL_FOR_SP">
                    {contract.terms.salvage_rights === 'Exchange'
                      ? `Exchange 25% (${Math.floor((salvageBv2 / 2) * 0.25)} ремонт. SP)`
                      : `Получить долю SP (${Math.floor((salvageBv2 / 2) * (contract.terms.salvage_rights_percent / 100))} SP)`}
                  </option>
                  {contract.terms.salvage_rights !== 'Exchange' && (
                    <option value="BUY_TO_FORCE">
                      Выкупить в ангар за {Math.floor(salvageBv2 / 2)} SP
                    </option>
                  )}
                </select>
              </div>
            </div>
            <button
              type="button"
              onClick={() => salvageMutation.mutate()}
              disabled={salvageMutation.isPending}
              className="bg-bt-amber hover:bg-amber-600 text-slate-950 font-bold px-4 py-2 rounded text-xs"
            >
              Оформить трофей
            </button>
          </section>
        )}

        {/* Раздел 4: Медблок и найм пилотов */}
        {activeSection === 'medical' && (
          <section className="grid grid-cols-1 lg:grid-cols-2 gap-6 text-left">
            <div className="bg-bt-card border border-bt-border rounded-xl p-5 space-y-3">
              <h2 className="text-sm font-bold uppercase text-bt-amber">Медблок (30 SP/рана, лимит 2/мес.)</h2>
              {force.pilots.map((p) => (
                <div key={p.id} className="bg-slate-900/80 border border-bt-border p-3 rounded flex items-center justify-between gap-3 text-xs">
                  <div>
                    <div className="font-bold text-white flex items-center gap-1.5">
                      {p.is_dead && <Skull className="w-3.5 h-3.5 text-red-400 shrink-0" />}
                      {p.name}
                    </div>
                    <div className="text-[11px] text-slate-400 mt-0.5">
                      {p.is_dead
                        ? 'Погиб в бою (KIA)'
                        : `Раны: ${p.wounds}/6 • Вылечено в этом мес.: ${p.wounds_healed_this_month}/2`}
                    </div>
                  </div>

                  <div className="flex items-center gap-2 shrink-0">
                    {!p.is_dead && p.wounds > 0 && p.wounds_healed_this_month < 2 && (
                      <button
                        type="button"
                        onClick={() => healMutation.mutate({ pilotId: p.id, wounds: 1 })}
                        disabled={healMutation.isPending}
                        className="bg-emerald-700 hover:bg-emerald-600 text-white font-bold px-3 py-1.5 rounded text-xs"
                      >
                        Вылечить 1 рану
                      </button>
                    )}

                    <button
                      type="button"
                      onClick={() => {
                        if (window.confirm(`Уволить пилота ${p.name} из ростера отряда?`)) {
                          dismissPilotMutation.mutate(p.id);
                        }
                      }}
                      disabled={dismissPilotMutation.isPending}
                      className="bg-rose-950/70 hover:bg-rose-900 border border-rose-500/40 text-rose-200 font-bold px-2.5 py-1.5 rounded text-xs"
                    >
                      Уволить
                    </button>
                  </div>
                </div>
              ))}
            </div>

            <div className="bg-bt-card border border-bt-border rounded-xl p-5 space-y-3">
              <h2 className="text-sm font-bold uppercase text-bt-amber flex items-center gap-1.5">
                <UserPlus className="w-4 h-4" /> Найм нового персонала
              </h2>
              <div className="space-y-3 text-xs">
                <input
                  placeholder="Имя / позывной пилота"
                  value={hireName}
                  onChange={(e) => setHireName(e.target.value)}
                  className="w-full bg-slate-900 border border-bt-border rounded px-3 py-2 text-white"
                />
                <select
                  value={hireType}
                  onChange={(e) => setHireType(e.target.value as PilotType)}
                  className="w-full bg-slate-900 border border-bt-border rounded px-3 py-2 text-white"
                >
                  <option value="NAMED_PILOT">Named Pilot — 150 SP (Edge 1)</option>
                  <option value="MECHWARRIOR">Non-named MechWarrior/Crew — 100 SP</option>
                  <option value="BATTLE_ARMOR">Battle Armor Trooper — 20 SP</option>
                </select>
                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <span className="text-slate-400 block text-[10px] mb-0.5">Gunnery</span>
                    <input
                      type="number"
                      min={0}
                      max={6}
                      value={hireGunnery}
                      onChange={(e) => setHireGunnery(Number(e.target.value))}
                      className="w-full bg-slate-900 border border-bt-border rounded px-3 py-2 text-white font-mono"
                    />
                  </div>
                  <div>
                    <span className="text-slate-400 block text-[10px] mb-0.5">Piloting</span>
                    <input
                      type="number"
                      min={0}
                      max={7}
                      value={hirePiloting}
                      onChange={(e) => setHirePiloting(Number(e.target.value))}
                      className="w-full bg-slate-900 border border-bt-border rounded px-3 py-2 text-white font-mono"
                    />
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => hireMutation.mutate()}
                  disabled={!hireName.trim() || hireMutation.isPending}
                  className="w-full bg-bt-amber hover:bg-amber-600 text-slate-950 font-bold py-2.5 rounded text-xs disabled:opacity-40"
                >
                  Нанять в штат отряда
                </button>
              </div>
            </div>
          </section>
        )}

        {/* Хронология (таймлайн) контракта */}
        <section className="bg-bt-card border border-bt-border rounded-xl p-5 space-y-4 text-left">
          <h2 className="text-sm font-bold uppercase text-bt-amber flex items-center gap-2">
            <Coins className="w-4 h-4" /> Хронология событий контракта
          </h2>

          {/* Закреплённая стартовая карточка условий, бриффинга и спецправил в таймлайне */}
          <div className="border-l-2 border-bt-amber pl-4 py-2.5 space-y-1.5 text-xs bg-slate-900/50 rounded-r pr-4 text-left">
            <div className="font-bold text-white leading-relaxed">
              Условия контракта: Base Pay {contract.terms.base_payment_percent}% ({monthlyBasePay} SP/мес.) • Command: {contract.terms.command_rights} • Salvage: {contract.terms.salvage_rights} {contract.terms.salvage_rights_percent}% • Support: {contract.terms.support_rights} {contract.terms.support_rights_percent}% • Transport: {contract.terms.transport_coverage_percent}%
            </div>
            {contract.briefing && (
              <p className="text-slate-300 leading-relaxed">
                <strong className="text-slate-200">Briefing:</strong> {contract.briefing}
              </p>
            )}
            {contract.special_rules && Object.keys(contract.special_rules).length > 0 && (
              <div className="text-slate-300 space-y-0.5 leading-relaxed">
                {Object.entries(contract.special_rules).map(([k, v]) => (
                  <div key={k}>
                    <strong className="text-slate-200 capitalize">{k}:</strong> {String(v)}
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="space-y-2.5">
            {logs.map((entry) => (
              <div
                key={entry.id}
                className="border-l-2 border-slate-600 pl-4 py-2.5 bg-slate-900/40 rounded-r pr-3 flex flex-col sm:flex-row sm:justify-between sm:items-start gap-2 sm:gap-4 text-xs text-left"
              >
                <div className="min-w-0 flex-1 space-y-1">
                  <div className="font-bold text-slate-100 leading-snug">{entry.title}</div>
                  <div className="text-slate-400 leading-relaxed break-words">{entry.description}</div>
                </div>
                <div className="shrink-0 font-mono flex sm:flex-col items-center sm:items-end justify-between gap-1">
                  {entry.sp_delta !== 0 && (
                    <span className={entry.sp_delta > 0 ? 'text-emerald-400 font-bold' : 'text-rose-400 font-bold'}>
                      {entry.sp_delta > 0 ? `+${entry.sp_delta}` : entry.sp_delta} SP
                    </span>
                  )}
                  {entry.reputation_delta !== 0 && (
                    <span className={entry.reputation_delta > 0 ? 'text-emerald-400 font-bold' : 'text-rose-400 font-bold'}>
                      {entry.reputation_delta > 0 ? `+${entry.reputation_delta}` : entry.reputation_delta} Rep
                    </span>
                  )}
                  <div className="text-[10px] text-slate-500">
                    {new Date(entry.created_at).toLocaleString()}
                  </div>
                </div>
              </div>
            ))}
          </div>
        </section>
      </main>
    </div>
  );
};