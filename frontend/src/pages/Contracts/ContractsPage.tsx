import React, { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useParams, Link, useNavigate } from 'react-router-dom';
import { contractsApi, forcesApi } from '../../api/services';
import type { ContractResponse, ContractTerms } from '../../types';
import { ContractNegotiationModal } from '../../components/domain/ContractNegotiationModal';
import {
  FileText,
  CheckCircle2,
  PlusCircle,
  ChevronLeft,
  Filter,
  Handshake,
  PenTool,
  SlidersHorizontal,
  ArrowUpRight,
} from 'lucide-react';

export const ContractsPage: React.FC = () => {
  const { forceId } = useParams<{ forceId?: string }>();
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  const [selectedEmployer, setSelectedEmployer] = useState<string>('');
  const [negotiatingContract, setNegotiatingContract] = useState<ContractResponse | null>(null);
  const [negotiatedOffers, setNegotiatedOffers] = useState<
    Record<string, { scale: number; terms: ContractTerms }>
  >({});

  // Загрузка активного отряда
  const { data: force } = useQuery({
    queryKey: ['force', forceId],
    queryFn: () => forcesApi.getForce(forceId!),
    enabled: !!forceId,
  });

  const { data: activeContract } = useQuery({
    queryKey: ['active-contract', forceId],
    queryFn: () => contractsApi.getActiveContract(forceId!),
    enabled: !!forceId,
  });

  // Загрузка доступных контрактов с учётом force_id
  const {
    data: contracts = [],
    isLoading,
  } = useQuery({
    queryKey: ['contracts', forceId, selectedEmployer],
    queryFn: () =>
      contractsApi.getAvailableContracts({
        ...(forceId ? { force_id: forceId } : {}),
        ...(selectedEmployer ? { employer: selectedEmployer } : {}),
      }),
  });

  // Мутация переговоров
  const negotiateMutation = useMutation({
    mutationFn: ({
      contractId,
      scale,
      terms,
    }: {
      contractId: string;
      scale: number;
      terms: ContractTerms;
    }) =>
      contractsApi.negotiateContract(contractId, forceId!, {
        scale,
        requested_terms: terms,
      }),
    onSuccess: (_data, variables) => {
      setNegotiatedOffers((prev) => ({
        ...prev,
        [variables.contractId]: {
          scale: variables.scale,
          terms: variables.terms,
        },
      }));
      queryClient.invalidateQueries({ queryKey: ['track-logs', forceId] });
    },
  });

  // Мутация подписания контракта
  const signMutation = useMutation({
    mutationFn: (contractId: string) => {
      const offer = negotiatedOffers[contractId];
      return contractsApi.signContract(
        contractId,
        forceId!,
        offer ? { scale: offer.scale, negotiated_terms: offer.terms } : { scale: 1 }
      );
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['contracts'] });
      queryClient.invalidateQueries({ queryKey: ['force', forceId] });
      queryClient.invalidateQueries({ queryKey: ['active-contract', forceId] });
      navigate(`/forces/${forceId}/active-contract`);
    },
    onError: (err: any) => {
      const detail = err?.response?.data?.detail;
      alert(typeof detail === 'string' ? detail : 'Не удалось подписать контракт');
    },
  });

  // Генерация процедурного контракта
  const generateMutation = useMutation({
    mutationFn: () =>
      contractsApi.generateContract(selectedEmployer ? { employer: selectedEmployer } : undefined),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['contracts'] });
    },
    onError: () => {
      alert('Не удалось сгенерировать новый контракт');
    },
  });

  const userReputation = force?.reputation_score ?? 1;

  return (
    <div className="min-h-screen bg-bt-bg text-white flex flex-col font-sans text-left">
      {/* Шапка навигации */}
      <header className="bg-bt-card border-b border-bt-border px-6 py-4 flex flex-wrap justify-between items-center gap-4">
        <div className="flex items-center gap-3">
          <Link
            to={forceId ? `/forces/${forceId}` : '/'}
            className="p-2 bg-slate-900 border border-bt-border rounded text-slate-400 hover:text-white transition-colors"
          >
            <ChevronLeft className="w-5 h-5" />
          </Link>
          <FileText className="w-8 h-8 text-bt-amber shrink-0" />
          <div>
            <h1 className="text-xl font-bold uppercase tracking-wide">Доска Контрактов</h1>
            <p className="text-xs text-slate-400">
              Выбор военных заказов в секторе Draconis Reach
            </p>
          </div>
        </div>

        <div className="flex items-center gap-4">
          <button
            type="button"
            onClick={() => generateMutation.mutate()}
            disabled={generateMutation.isPending}
            className="flex items-center gap-1.5 bg-slate-800 hover:bg-slate-700 border border-bt-border text-bt-amber font-bold px-3 py-2 rounded text-xs transition-colors disabled:opacity-50"
          >
            <PlusCircle className="w-4 h-4" /> Сгенерировать новый заказ
          </button>
        </div>
      </header>

      {/* Панель фильтрации */}
      <div className="bg-slate-900/60 border-b border-bt-border px-6 py-3 flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-2">
          <Filter className="w-4 h-4 text-bt-amber shrink-0" />
          <span className="text-xs uppercase font-bold text-slate-400">Наниматель:</span>
          <select
            value={selectedEmployer}
            onChange={(e) => setSelectedEmployer(e.target.value)}
            className="bg-slate-900 border border-bt-border rounded px-3 py-1 text-xs text-white focus:outline-none focus:border-bt-amber"
          >
            <option value="">Все фракции и наниматели</option>
            <option value="Draconis Combine">Draconis Combine</option>
            <option value="Federated Suns">Federated Suns</option>
            <option value="Raven Alliance">Raven Alliance</option>
            <option value="Clan Sea Fox">Clan Sea Fox</option>
            <option value="Republic of the Sphere">Republic of the Sphere</option>
            <option value="Mercenary">Mercenary</option>
          </select>
        </div>

        {force && (
          <div className="text-xs font-mono">
            <span className="text-slate-400">Репутация отряда {force.name}: </span>
            <span className="text-bt-amber font-bold">{force.reputation_score} pts</span>
          </div>
        )}
      </div>

      {/* Баннер активного контракта */}
      {activeContract && forceId && (
        <div className="max-w-7xl w-full mx-auto px-6 pt-5">
          <div className="bg-amber-950/40 border border-bt-amber/40 rounded-lg px-4 py-3 flex flex-wrap items-center justify-between gap-3 text-xs">
            <span className="text-slate-200">
              Отряд уже выполняет контракт <strong className="text-bt-amber">{activeContract.title}</strong>. Подписание нового заказа недоступно до завершения текущего.
            </span>
            <Link
              to={`/forces/${forceId}/active-contract`}
              className="inline-flex items-center gap-1 text-bt-amber font-bold hover:underline shrink-0"
            >
              Перейти к контракту <ArrowUpRight className="w-4 h-4" />
            </Link>
          </div>
        </div>
      )}

      {/* Список контрактов */}
      <main className="flex-1 p-6 max-w-7xl w-full mx-auto">
        {isLoading ? (
          <div className="text-center text-bt-amber py-12 font-mono animate-pulse">
            Поиск военных контрактов...
          </div>
        ) : contracts.length === 0 ? (
          <div className="bg-bt-card border border-bt-border p-8 rounded-lg text-center max-w-md mx-auto my-12">
            <p className="text-slate-400 text-sm mb-4">Доступные контракты не найдены.</p>
            <button
              type="button"
              onClick={() => generateMutation.mutate()}
              className="bg-bt-amber text-slate-950 font-bold px-4 py-2 rounded text-xs hover:bg-amber-600 transition-colors"
            >
              Сгенерировать случайный контракт
            </button>
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
            {contracts.map((contract) => {
              const negotiated = negotiatedOffers[contract.id];
              const displayTerms = negotiated?.terms ?? contract.terms;

              return (
                <div
                  key={contract.id}
                  className="bg-bt-card border border-bt-border rounded-lg p-5 flex flex-col justify-between space-y-4 shadow-xl text-left"
                >
                  <div className="space-y-3">
                    {/* Заголовок и статус */}
                    <div className="flex justify-between items-start gap-2">
                      <div className="min-w-0">
                        <h3 className="font-bold text-white text-base leading-snug">{contract.title}</h3>
                        <p className="text-xs font-mono text-bt-amber mt-0.5">
                          {contract.location_hot_spot} • {contract.primary_terrain}
                        </p>
                      </div>
                      {negotiated ? (
                        <span className="flex items-center gap-1 text-[10px] bg-amber-950/80 border border-bt-amber/40 text-bt-amber font-bold px-2 py-0.5 rounded shrink-0">
                          <SlidersHorizontal className="w-3 h-3" /> Scale {negotiated.scale}
                        </span>
                      ) : (
                        <span className="flex items-center gap-1 text-[10px] bg-emerald-950/80 border border-emerald-500/40 text-emerald-300 font-bold px-2 py-0.5 rounded shrink-0">
                          <CheckCircle2 className="w-3.5 h-3.5" /> Доступен
                        </span>
                      )}
                    </div>

                    {/* Параметры операции */}
                    <div className="text-xs text-slate-400 space-y-1 bg-slate-900/60 p-2.5 rounded border border-bt-border/40">
                      <div>
                        <span className="text-slate-500 font-bold uppercase text-[10px]">
                          Наниматель:
                        </span>{' '}
                        <span className="text-slate-200">{contract.employer}</span>
                      </div>
                      <div className="flex justify-between gap-2">
                        <span>
                          <span className="text-slate-500 font-bold uppercase text-[10px]">
                            Тип:
                          </span>{' '}
                          <span className="text-slate-200">{contract.action_type}</span>
                        </span>
                        <span className="font-mono text-slate-300 shrink-0">
                          {contract.length_months} мес. / {contract.intensity_tracks} трек.
                        </span>
                      </div>
                    </div>

                    {/* Бриффинг контракта */}
                    {contract.briefing && contract.briefing !== '-' && (
                      <div className="bg-slate-900/50 border-l-2 border-bt-amber px-3 py-2 rounded-r text-xs text-slate-300 leading-relaxed">
                        <span className="text-[10px] uppercase font-bold text-bt-amber block mb-0.5">
                          Briefing
                        </span>
                        {contract.briefing}
                      </div>
                    )}

                    {/* Сетка всех 5 условий контракта */}
                    <div className="grid grid-cols-2 sm:grid-cols-3 gap-2 bg-slate-900 p-2.5 rounded-lg border border-bt-border/50 font-mono text-xs">
                      <div>
                        <span className="text-slate-500 block text-[9px] uppercase font-sans">Base Pay</span>
                        <span className="text-bt-amber font-bold">{displayTerms.base_payment_percent}%</span>
                      </div>
                      <div>
                        <span className="text-slate-500 block text-[9px] uppercase font-sans">Command</span>
                        <span className="text-white text-[11px]">{displayTerms.command_rights}</span>
                      </div>
                      <div>
                        <span className="text-slate-500 block text-[9px] uppercase font-sans">Transport</span>
                        <span className="text-white text-[11px]">{displayTerms.transport_coverage_percent}%</span>
                      </div>
                      <div className="col-span-1 sm:col-span-2">
                        <span className="text-slate-500 block text-[9px] uppercase font-sans">Salvage</span>
                        <span className="text-white text-[11px]">
                          {displayTerms.salvage_rights} ({displayTerms.salvage_rights_percent}%)
                        </span>
                      </div>
                      <div>
                        <span className="text-slate-500 block text-[9px] uppercase font-sans">Support</span>
                        <span className="text-emerald-300 font-bold text-[11px]">
                          {displayTerms.support_rights} {displayTerms.support_rights_percent}%
                        </span>
                      </div>
                    </div>

                    {/* Особые правила и условия победы */}
                    {contract.special_rules && Object.keys(contract.special_rules).length > 0 && (
                      <div className="bg-slate-900/40 border border-bt-border/40 rounded p-2.5 text-[11px] text-slate-300 space-y-1 max-h-32 overflow-y-auto leading-relaxed">
                        <span className="text-[10px] uppercase font-bold text-slate-400 block">
                          Special Rules & Victory Conditions
                        </span>
                        {Object.entries(contract.special_rules).map(([key, val]) => (
                          <div key={key}>
                            <strong className="text-bt-amber uppercase">{key}: </strong>
                            <span>{String(val)}</span>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>

                  {/* Кнопки действий */}
                  <div className="pt-3 border-t border-bt-border/60 flex items-center gap-2">
                    {forceId && (
                      <>
                        <button
                          type="button"
                          onClick={() => setNegotiatingContract(contract)}
                          className="flex-1 flex items-center justify-center gap-1 bg-slate-800 hover:bg-slate-700 border border-bt-border text-slate-200 font-bold py-2 rounded text-xs transition-colors"
                        >
                          <Handshake className="w-3.5 h-3.5 text-bt-amber" /> Переговоры
                        </button>

                        <button
                          type="button"
                          onClick={() => signMutation.mutate(contract.id)}
                          disabled={contract.is_signed || !!activeContract || signMutation.isPending}
                          title={activeContract ? 'У отряда уже есть активный контракт' : undefined}
                          className="flex-1 flex items-center justify-center gap-1 bg-bt-amber hover:bg-amber-600 text-slate-950 font-bold py-2 rounded text-xs transition-colors disabled:opacity-40 disabled:cursor-not-allowed"
                        >
                          <PenTool className="w-3.5 h-3.5" />{' '}
                          {contract.is_signed ? 'Подписан' : activeContract ? 'Занято' : 'Подписать'}
                        </button>
                      </>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </main>

      {/* Модалка переговоров */}
      {negotiatingContract && forceId && (
        <ContractNegotiationModal
          contract={negotiatingContract}
          userReputation={userReputation}
          isOpen={!!negotiatingContract}
          onClose={() => setNegotiatingContract(null)}
          isPending={negotiateMutation.isPending}
          onConfirmTerms={async (scale, terms) => {
            await negotiateMutation.mutateAsync({
              contractId: negotiatingContract.id,
              scale,
              terms,
            });
          }}
        />
      )}
    </div>
  );
};