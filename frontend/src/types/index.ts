export const Faction = {
  DRACONIS_COMBINE: "Draconis Combine",
  FEDERATED_SUNS: "Federated Suns",
  RAVEN_ALLIANCE: "Raven Alliance",
  CLAN_SEA_FOX: "Clan Sea Fox",
  REPUBLIC_OF_THE_SPHERE: "Republic of the Sphere",
  MERCENARY: "Mercenary"
} as const;

export type Faction = (typeof Faction)[keyof typeof Faction];

export const UnitStatus = {
  OPERATIONAL: 'Operational',
  ARMOR_DAMAGE: 'Armor damage',
  STRUCTURE_DAMAGE: 'Structure damage',
  CRIPPLED: 'Crippled',
  DESTROYED: 'Destroyed',
  TRULY_DESTROYED: 'Truly destroyed',
} as const;
export type UnitStatus = (typeof UnitStatus)[keyof typeof UnitStatus];

export const WeightClass = {
  LIGHT: "Light",
  MEDIUM: "Medium",
  HEAVY: "Heavy",
  ASSAULT: "Assault"
} as const;
export type WeightClass = (typeof WeightClass)[keyof typeof WeightClass];

export type PilotType = 'NAMED_PILOT' | 'MECHWARRIOR' | 'BATTLE_ARMOR';

export interface NamedPilot {
  id: string;
  force_id?: string | null;
  name: string;
  pilot_type: PilotType;
  gunnery: number;
  piloting: number;
  experience_points: number;
  total_xp_earned: number;
  edge_points: number;
  special_abilities: string[];
  wounds: number;
  wounds_healed_this_month: number;
  is_dead: boolean;
  is_temporary_hire: boolean;
}

export interface MechUnit {
  id: string;
  force_id?: string | null;
  chassis: string;
  model: string;
  tonnage: number;
  weight_class: WeightClass;
  bv2: number;
  is_clan_tech: boolean;
  status: UnitStatus;
  assigned_pilot_id?: string | null;
}

export interface StartingMechSelection {
  chassis: string;
  model: string;
  tonnage: number;
  weight_class: WeightClass;
  bv2: number;
}

export interface ForceCreate {
  name: string;
  sponsoring_faction: Faction;
  starting_pilot_names: [string, string];
  selected_mechs: StartingMechSelection[];
}

export interface ForceResponse {
  id: string;
  owner_id: string;
  name: string;
  sponsoring_faction: Faction;
  support_points: number;
  restricted_repair_sp: number;
  reputation_score: number;
  units: MechUnit[];
  pilots: NamedPilot[];
}

export interface AssignPilotRequest {
  unit_id: string;
  pilot_id?: string | null;
}

export interface StartingFactionOption {
  faction: Faction;
  display_name: string;
  description: string;
  available_rat_mechs: StartingMechSelection[];
}

export interface StartingOptionsResponse {
  available_factions: StartingFactionOption[];
  max_starting_mechs: number;
  max_starting_bv2: number;
  starting_sp: number;
  starting_reputation: number;
  starting_pilots_count: number;
  starting_xp_per_pilot: number;
}

export type SkillUpgrade = {
  upgrade_type: "gunnery" | "piloting";
};

export type EdgeUpgrade = {
  upgrade_type: "edge";
};

export type AbilityUpgrade = {
  upgrade_type: "ability";
  ability_name: string;
};

export type PilotUpgradeRequest = SkillUpgrade | EdgeUpgrade | AbilityUpgrade;

export type CommandRights = 'Integrated' | 'House' | 'Liaison' | 'Independent';
export type SalvageRights = 'None' | 'Exchange' | 'Percent' | 'Full';
export type SupportRights = 'None' | 'Straight' | 'Battle';

export interface ContractTerms {
  base_payment_percent: number;
  command_rights: CommandRights;
  salvage_rights: SalvageRights;
  salvage_rights_percent: number;
  support_rights: SupportRights;
  support_rights_percent: number;
  transport_coverage_percent: number;
  base_pay_step?: number | null;
  command_rights_step?: number | null;
  salvage_rights_step?: number | null;
  support_rights_step?: number | null;
  transport_step?: number | null;
}

export interface ContractResponse {
  id: string;
  title: string;
  employer: string;
  location_hot_spot: string;
  primary_terrain: string;
  action_type: string;
  length_months: number;
  intensity_tracks: number;
  tags: string[];
  briefing: string;
  terms: ContractTerms;
  negotiation_rules: Record<string, any>;
  special_rules: Record<string, string>;
  is_signed: boolean;
  is_completed: boolean;
}

export interface SignedContractResponse {
  id: string;
  force_id: string;
  s3_contract_id: string;
  title: string;
  employer: string;
  location_hot_spot: string;
  primary_terrain: string;
  action_type: string;
  briefing: string;
  length_months: number;
  months_paid: number;
  intensity_tracks: number;
  tracks_completed: number;
  scale: number;
  transport_paid: boolean;
  terms: ContractTerms;
  special_rules: Record<string, string>;
  status: 'ACTIVE' | 'COMPLETED' | 'FAILED' | 'BREACHED';
  signed_at: string;
  completed_at?: string | null;
}

export interface TrackLogResponse {
  id: string;
  force_id: string;
  contract_id?: string | null;
  track_id?: string | null;
  category: 'COMBAT' | 'NON_COMBAT';
  event_type: string;
  title: string;
  description: string;
  sp_delta: number;
  reputation_delta: number;
  metadata_json: Record<string, any>;
  created_at: string;
}

export interface PilotTrackPerformance {
  pilot_id: string;
  survived: boolean;
  wounds_taken: number;
  objectives_completed: number;
  kills: number;
  is_mvp: boolean;
  sp_allocated_to_xp: number;
}

export interface UnitTrackOutcome {
  unit_id: string;
  status: UnitStatus;
}

export interface TrackCompletionRequest {
  contract_id?: string | null;
  completed_objectives_ids: string[];
  pilot_performances: PilotTrackPerformance[];
  unit_outcomes: UnitTrackOutcome[];
  armor_damaged_unit_ids?: string[];
  struct_damaged_unit_ids?: string[];
  crippled_unit_ids?: string[];
  destroyed_unit_ids?: string[];
  truly_destroyed_unit_ids?: string[];
}