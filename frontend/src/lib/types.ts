// Types mirroring the RED QUEEN backend contract.

export interface GenerationMetrics {
  generation: number;
  n_schemes: number;
  evasion_rate: number;        // both-head "gold" evasion
  evasion_pressure: number;    // headline multi-objective evasion (partial credit)
  partial_evasion_rate: number;
  catch_rate: number;
  mean_head_a: number;
  mean_head_b: number;
  mean_fitness: number;
  mean_novelty: number;
  mean_realism: number;
  reward_hack_rate: number;
  n_promoted: number;
  codex_size: number;
  holdout_pr_auc: number;
  holdout_roc_auc: number;
  coverage: number;
  mean_time_to_detection: number;
}

export interface Oscillation {
  is_oscillating: boolean;
  sign_changes: number;
  amplitude: number;
  mean_evasion: number;
  verdict: string;
  series: number[];
}

export interface SchemeRecord {
  scheme_id: string;
  title: string;
  family: string;
  persona: string;
  generation: number;
  n_entities: number;
  n_flows: number;
  head_a: number;
  head_b: number;
  caught_by_a: boolean;
  caught_by_b: boolean;
  evaded_both: boolean;
  evasion: number;
  novelty: number;
  realism: number;
  fitness: number;
  reward_hack: boolean;
  promoted: boolean;
  parent_ids: string[];
  tactics: string[];
}

export interface CodexEntry {
  entry_id: string;
  scheme_id: string;
  narrative: string;
  spec: SchemeSpec;
  graph_signature: number[];
  detection_rule: string;
  closest_precedent: string;
  precedent_distance: number;
  generation_discovered: number;
  evasion_history: boolean[];
  fitness_trace: number[];
  recall_now: number;
  created_at: string;
}

export interface SchemeSpec {
  scheme_id: string;
  typology_family: string;
  title: string;
  entities: { id: string; type: string; jurisdiction: string; is_controlled: boolean }[];
  flows: {
    src: string; dst: string; amount_pattern: string; timing: string;
    base_amount: number; repetitions: number; note?: string | null;
  }[];
  obfuscation_tactics: string[];
  rationale: string;
  parent_ids: string[];
  generation: number;
  persona: string;
}

export interface RunState {
  run_id: string;
  generation: number;
  history: GenerationMetrics[];
  oscillation: Oscillation;
  codex_summary: {
    n_entries: number; n_no_precedent: number;
    by_family: Record<string, number>; avg_evasion_gens: number;
  };
  scheme_records: SchemeRecord[];
  adversary_backend: string;
  embed_mode: string;
  status?: string;
  background?: Record<string, number>;
  config?: Record<string, unknown>;
}

export interface Persona {
  name: string; family: string; blurb: string;
  tactics: string[]; entities: string[];
}

export interface Typology {
  id: string; family: string; title: string; text: string; reference: string;
}

export interface LoopEvent {
  run_id: string;
  generation: number;
  type: string;
  ts: number;
  [k: string]: unknown;
}

export interface RunSummary {
  run_id: string; generation: number; codex_size: number;
  oscillation: string; live: boolean; status: string;
}

export const FAMILY_LABELS: Record<string, string> = {
  trade_based: "Trade-Based",
  shell_layering: "Shell Layering",
  crypto_mixing: "Crypto Mixing",
  smurfing: "Smurfing",
  wash_trading: "Wash Trading",
  mule_network: "Mule Network",
};

export const FAMILY_COLORS: Record<string, string> = {
  trade_based: "#ffb13b",
  shell_layering: "#9b7bff",
  crypto_mixing: "#2ce5d6",
  smurfing: "#ff3b6b",
  wash_trading: "#3be88b",
  mule_network: "#6f8cff",
};
