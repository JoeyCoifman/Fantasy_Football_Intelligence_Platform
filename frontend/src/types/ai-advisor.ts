export type AIAgreement =
  | "agree"
  | "disagree"
  | "uncertain"
  | "not_applicable";

export type AIAdvisorResult = {
  decision: string;
  decision_code?:
    | "accept"
    | "lean_accept"
    | "neutral"
    | "lean_reject"
    | "reject"
    | null;
  agreement_with_algorithm: AIAgreement;
  summary: string;
  key_reasons: string[];
  risks: string[];
  context_that_mattered: string[];
  confidence: number;
  recommended_player_id?: string | null;
  trade_action?: "accept" | "reject" | "hold" | null;
};

export type AIDecisionVerdict =
  | "ACCEPT"
  | "LEAN_ACCEPT"
  | "NEUTRAL"
  | "LEAN_REJECT"
  | "REJECT";

export type AIAdvisorDecisionMetadata = {
  algorithm_verdict: AIDecisionVerdict;
  ai_verdict: AIDecisionVerdict | null;
  ai_agreement: AIAgreement;
  ai_confidence: number;
  ai_override_applied: boolean;
  final_verdict: AIDecisionVerdict;
  final_verdict_source:
    | "algorithm"
    | "ai_override";
};

export type AIAdvisorResponse = {
  provider: "mock" | "ollama" | "openrouter";
  model: string | null;
  processing_time_seconds: number | null;
  cached?: boolean;
  result: AIAdvisorResult;
  decision_metadata?: AIAdvisorDecisionMetadata | null;
  evidence?: Record<string, unknown>;
};

export type AIAdvisorStatus = {
  provider: string;
  model: string | null;
  status: string;
};

export type AIDraftAnalysisRequest = {
  league_id: number;
  is_user_turn: boolean;
  season: number;
  week: number;
  scoring_format: string;
  candidate_player_ids: string[];
  algorithm_recommendation: Record<string, unknown>;
  team_context: Record<string, unknown>;
};

export type AITradeAnalysisRequest = {
  league_id: number;
  season: number;
  week: number;
  scoring_format: string;
  giving_player_ids: string[];
  receiving_player_ids: string[];
  algorithm_analysis: Record<string, unknown>;
  team_context: Record<string, unknown>;
};

export type AIPlayerAnalysisRequest = {
  player_id: string;
  season: number;
  week: number;
  scoring_format: string;
};
