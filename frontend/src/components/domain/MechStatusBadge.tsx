import React from 'react';
import { UnitStatus } from '../../types';

interface MechStatusBadgeProps {
  status: UnitStatus;
}

export const MechStatusBadge: React.FC<MechStatusBadgeProps> = ({ status }) => {
  switch (status) {
    case UnitStatus.OPERATIONAL:
      return (
        <span className="px-2.5 py-1 rounded text-[11px] font-bold uppercase bg-emerald-950/80 text-emerald-400 border border-emerald-500/40">
          Operational
        </span>
      );
    case UnitStatus.ARMOR_DAMAGE:
      return (
        <span className="px-2.5 py-1 rounded text-[11px] font-bold uppercase bg-sky-950/80 text-sky-300 border border-sky-500/40">
          Armor damage
        </span>
      );
    case UnitStatus.STRUCTURE_DAMAGE:
      return (
        <span className="px-2.5 py-1 rounded text-[11px] font-bold uppercase bg-amber-950/80 text-amber-300 border border-amber-500/40">
          Structure damage
        </span>
      );
    case UnitStatus.CRIPPLED:
      return (
        <span className="px-2.5 py-1 rounded text-[11px] font-bold uppercase bg-orange-950/80 text-orange-400 border border-orange-500/40">
          Crippled
        </span>
      );
    case UnitStatus.DESTROYED:
      return (
        <span className="px-2.5 py-1 rounded text-[11px] font-bold uppercase bg-rose-950/80 text-rose-300 border border-rose-500/40">
          Destroyed
        </span>
      );
    case UnitStatus.TRULY_DESTROYED:
      return (
        <span className="px-2.5 py-1 rounded text-[11px] font-bold uppercase bg-red-950 text-red-400 border border-red-500/60">
          Truly destroyed
        </span>
      );
    default:
      return (
        <span className="px-2.5 py-1 rounded text-[11px] font-bold uppercase bg-slate-800 text-slate-300">
          {status}
        </span>
      );
  }
};