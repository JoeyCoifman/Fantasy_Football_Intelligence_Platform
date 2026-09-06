"""Fantasy IQ AI reasoning service."""

from __future__ import annotations

import time
import hashlib
import json
from typing import Any

from sqlalchemy.orm import Session

from app.config import settings
from services.player_injuries import get_player_injury
from schemas.ai_advisor import (
    AIAdvisorResult,
    AIAdvisorResponse,
)
from services.ai_advisor.mock_provider import (
    MockAIProvider,
)
from services.ai_advisor.openrouter_provider import (
    OpenRouterProvider,
)
from services.ai_advisor.prompt_builder import (
    SYSTEM_PROMPT,
)
from services.ai_advisor.decision import (
    normalize_decision_verdict,
    resolve_trade_ai_decision,
)
from services.context_engine import (
    ContextService,
)
from services.player_projection_service import (
    fetch_player_projection,
    is_2026_ppr_projection_context,
)


class AIAdvisorService:
    """AI reasoning layer above Fantasy IQ analytics."""

    _cache: dict[
        str,
        tuple[float, AIAdvisorResponse],
    ] = {}

    def __init__(
        self,
        database: Session,
    ) -> None:
        self.database = database

        self.context = ContextService(
            database
        )

        self.provider = (
            self._build_provider()
        )

    # ------------------------------------------------------------------
    # PROVIDER
    # ------------------------------------------------------------------

    def _build_provider(self):
        """Create the configured AI provider."""

        provider_name = (
            settings.FANTASY_IQ_AI_PROVIDER
            .strip()
            .lower()
        )

        if provider_name == "openrouter":
            return OpenRouterProvider()

        if provider_name == "mock":
            return MockAIProvider()

        raise RuntimeError("Unsupported AI provider. Configure FANTASY_IQ_AI_PROVIDER=openrouter.")

    # ------------------------------------------------------------------
    # EXECUTION
    # ------------------------------------------------------------------

    def _run(
        self,
        evidence: dict[str, Any],
    ) -> AIAdvisorResponse:
        """Run structured evidence through the configured AI provider."""
        cache_key = self._cache_key(evidence)
        cached_response = self._get_cached_response(cache_key)

        if cached_response is not None:
            return cached_response

        start_time = time.perf_counter()

        raw = self.provider.generate_json(
            system_prompt=SYSTEM_PROMPT,
            payload=evidence,
        )
        normalized_raw = (
            self._normalize_provider_result(
                raw,
                evidence=evidence,
            )
        )

        elapsed_seconds = round(
            time.perf_counter()
            - start_time,
            2,
        )

        result = AIAdvisorResult(
            **normalized_raw
        )

        response = AIAdvisorResponse(
            provider=self.provider.name,
            model=getattr(
                self.provider,
                "model",
                None,
            ),
            processing_time_seconds=(
                elapsed_seconds
            ),
            result=result,
            evidence=evidence,
        )

        self._cache[cache_key] = (
            time.time(),
            response,
        )

        return response

    def _cache_key(
        self,
        evidence: dict[str, Any],
    ) -> str:
        """Return a stable cache key for compact AI evidence."""
        payload = {
            "provider": self.provider.name,
            "model": getattr(
                self.provider,
                "model",
                None,
            ),
            "evidence": evidence,
        }
        serialized_payload = json.dumps(
            payload,
            sort_keys=True,
            separators=(",", ":"),
            default=str,
        )
        return hashlib.sha256(
            serialized_payload.encode("utf-8")
        ).hexdigest()

    def _get_cached_response(
        self,
        cache_key: str,
    ) -> AIAdvisorResponse | None:
        cached = self._cache.get(cache_key)

        if cached is None:
            return None

        created_at, response = cached
        if (
            time.time() - created_at
            > settings.FANTASY_IQ_AI_CACHE_TTL_SECONDS
        ):
            self._cache.pop(cache_key, None)
            return None

        return response.model_copy(
            update={
                "cached": True,
                "processing_time_seconds": 0.0,
            },
            deep=True,
        )

    @staticmethod
    def _normalize_provider_result(
        raw: dict[str, Any],
        evidence: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Coerce common LLM JSON drift before schema validation."""
        normalized = (
            AIAdvisorService._unwrap_provider_result(
                raw
            )
        )

        if (
            "players" in normalized
            and "decision" not in normalized
        ):
            normalized = (
                AIAdvisorService._normalize_ranked_player_result(
                    normalized,
                    evidence=evidence,
                )
            )

        normalized["decision"] = (
            AIAdvisorService._normalize_required_text(
                normalized.get("decision"),
                fallback=AIAdvisorService._fallback_decision(
                    evidence
                ),
            )
        )

        fallback_summary = (
            "The supplied context was reviewed, but the AI "
            "response did not include a complete explanation."
        )

        normalized["summary"] = (
            AIAdvisorService._normalize_required_text(
                normalized.get("summary"),
                fallback=fallback_summary,
            )
        )

        normalized["agreement_with_algorithm"] = (
            AIAdvisorService._normalize_agreement(
                normalized.get(
                    "agreement_with_algorithm"
                )
            )
        )

        normalized["confidence"] = (
            AIAdvisorService._normalize_confidence(
                normalized.get("confidence")
            )
        )

        for field_name in (
            "key_reasons",
            "risks",
            "context_that_mattered",
        ):
            normalized[field_name] = (
                AIAdvisorService._normalize_text_list(
                    normalized.get(field_name)
                )
            )

        if not normalized["key_reasons"]:
            normalized["key_reasons"] = (
                AIAdvisorService._fallback_key_reasons(
                    evidence
                )
            )

        if (
            normalized["summary"] == fallback_summary
            and normalized["key_reasons"]
        ):
            normalized["summary"] = normalized[
                "key_reasons"
            ][0]

        decision_code = normalize_decision_verdict(
            normalized.get("decision_code")
        )
        normalized["decision_code"] = (
            decision_code.lower()
            if decision_code is not None
            else None
        )

        trade_action = normalized.get(
            "trade_action"
        )
        if isinstance(trade_action, str):
            normalized_trade_action = (
                trade_action.strip().lower()
            )
            normalized["trade_action"] = (
                normalized_trade_action
                if normalized_trade_action
                in {"accept", "reject", "hold"}
                else None
            )
        else:
            normalized["trade_action"] = None

        recommended_player_id = normalized.get(
            "recommended_player_id"
        )
        normalized["recommended_player_id"] = (
            recommended_player_id.strip()
            if isinstance(
                recommended_player_id,
                str,
            )
            and recommended_player_id.strip()
            else None
        )

        return normalized

    @staticmethod
    def _unwrap_provider_result(
        raw: dict[str, Any],
    ) -> dict[str, Any]:
        if not isinstance(raw, dict):
            return {}

        for wrapper_key in (
            "result",
            "analysis",
            "recommendation",
            "response",
        ):
            wrapped = raw.get(wrapper_key)
            if isinstance(wrapped, dict):
                return dict(wrapped)

        return dict(raw)

    @staticmethod
    def _normalize_ranked_player_result(
        raw: dict[str, Any],
        *,
        evidence: dict[str, Any] | None,
    ) -> dict[str, Any]:
        normalized = dict(raw)
        ranked_players = raw.get("players")
        first_player = (
            ranked_players[0]
            if isinstance(ranked_players, list)
            and ranked_players
            and isinstance(
                ranked_players[0],
                dict,
            )
            else {}
        )

        player_name = (
            AIAdvisorService._first_text_value(
                first_player,
                (
                    "display_name",
                    "name",
                    "player_name",
                ),
            )
        )
        player_id = (
            AIAdvisorService._first_text_value(
                first_player,
                (
                    "player_id",
                    "id",
                    "gsis_id",
                ),
            )
        )
        ranking_reasons = (
            AIAdvisorService._ranked_player_reasons(
                ranked_players
            )
        )
        reason = (
            ranking_reasons[0]
            if ranking_reasons
            else ""
        )

        if player_id and not normalized.get(
            "recommended_player_id"
        ):
            normalized["recommended_player_id"] = (
                player_id
            )

        if player_name:
            normalized.setdefault(
                "decision",
                f"Consider {player_name} at this pick.",
            )
        else:
            normalized.setdefault(
                "decision",
                AIAdvisorService._fallback_decision(
                    evidence
                ),
            )

        normalized.setdefault(
            "summary",
            reason
            or (
                "The supplied draft context was reviewed, but the "
                "response only returned player rankings."
            ),
        )

        if ranking_reasons and not normalized.get(
            "key_reasons"
        ):
            normalized["key_reasons"] = (
                ranking_reasons
            )

        return normalized

    @staticmethod
    def _ranked_player_reasons(
        ranked_players: Any,
    ) -> list[str]:
        if not isinstance(ranked_players, list):
            return []

        reasons: list[str] = []

        for index, player in enumerate(
            ranked_players[:4],
            start=1,
        ):
            if not isinstance(player, dict):
                continue

            player_name = (
                AIAdvisorService._first_text_value(
                    player,
                    (
                        "display_name",
                        "name",
                        "player_name",
                    ),
                )
            )
            reason = (
                AIAdvisorService._first_text_value(
                    player,
                    (
                        "reason",
                        "rationale",
                        "analysis",
                        "summary",
                        "recommendation",
                        "explanation",
                    ),
                )
            )

            if reason:
                if player_name and player_name not in reason:
                    reasons.append(
                        f"{player_name}: {reason}"
                    )
                else:
                    reasons.append(reason)
                continue

            details = (
                AIAdvisorService._player_detail_parts(
                    player
                )
            )
            if details:
                label = (
                    player_name
                    or f"Rank {index} player"
                )
                reasons.append(
                    f"{label}: {', '.join(details)}."
                )

        return reasons

    @staticmethod
    def _player_detail_parts(
        player: dict[str, Any],
    ) -> list[str]:
        labels = {
            "position": "position",
            "team": "team",
            "projected_ppg": "projected PPG",
            "fantasy_points_per_game": "PPG",
            "draft_score": "draft score",
            "value_over_replacement": "VOR",
            "adp": "ADP",
            "tier": "tier",
        }
        parts: list[str] = []

        for key, label in labels.items():
            value = player.get(key)
            if value is None:
                projection = player.get(
                    "projection"
                )
                if isinstance(projection, dict):
                    value = projection.get(key)

            if value is None or value == "":
                continue

            parts.append(f"{label} {value}")

        return parts[:5]

    @staticmethod
    def _fallback_key_reasons(
        evidence: dict[str, Any] | None,
    ) -> list[str]:
        if not evidence:
            return []

        baseline = evidence.get(
            "baseline_recommendation",
            {},
        )
        if not isinstance(baseline, dict):
            return []

        reasons = (
            AIAdvisorService._normalize_text_list(
                baseline.get("reason_points")
            )
        )

        comparison = baseline.get(
            "next_best_comparison"
        )
        if isinstance(comparison, dict):
            comparison_text = (
                AIAdvisorService._normalize_text_item(
                    comparison.get("explanation")
                )
            )
            if comparison_text:
                reasons.append(comparison_text)

        if not reasons:
            score_reason = (
                AIAdvisorService._score_breakdown_reason(
                    baseline
                )
            )
            if score_reason:
                reasons.append(score_reason)

        team_reason = (
            AIAdvisorService._team_context_reason(
                baseline
            )
        )
        if team_reason:
            reasons.append(team_reason)

        return list(dict.fromkeys(reasons))[:4]

    @staticmethod
    def _score_breakdown_reason(
        baseline: dict[str, Any],
    ) -> str:
        recommended_player = baseline.get(
            "recommended_player",
            {},
        )
        score_breakdown = baseline.get(
            "score_breakdown",
            {},
        )
        if not isinstance(
            recommended_player,
            dict,
        ) or not isinstance(
            score_breakdown,
            dict,
        ):
            return ""

        player_name = (
            AIAdvisorService._first_text_value(
                recommended_player,
                (
                    "display_name",
                    "name",
                    "player_name",
                ),
            )
        )
        final_score = score_breakdown.get(
            "final_draft_score"
        )
        player_value = score_breakdown.get(
            "player_value"
        )

        if not player_name or final_score is None:
            return ""

        if player_value is None:
            return (
                f"{player_name} carries a {final_score} "
                "draft score in the current draft context."
            )

        return (
            f"{player_name} carries a {final_score} draft score "
            f"from {player_value} player value before roster and "
            "draft-context adjustments."
        )

    @staticmethod
    def _team_context_reason(
        baseline: dict[str, Any],
    ) -> str:
        team_context = baseline.get(
            "team_context",
            {},
        )
        if not isinstance(team_context, dict):
            return ""

        biggest_need = team_context.get(
            "biggest_need"
        )
        open_slots = team_context.get(
            "open_starter_slots"
        )

        if biggest_need and open_slots is not None:
            return (
                f"Roster context shows {biggest_need} as the biggest "
                f"need with {open_slots} open starter slots."
            )

        if biggest_need:
            return (
                f"Roster context shows {biggest_need} as the biggest need."
            )

        return ""

    @staticmethod
    def _fallback_decision(
        evidence: dict[str, Any] | None,
    ) -> str:
        baseline = (
            evidence.get(
                "baseline_recommendation",
                {},
            )
            if evidence
            else {}
        )
        recommended_player = (
            baseline.get(
                "recommended_player",
                {},
            )
            if isinstance(baseline, dict)
            else {}
        )

        if isinstance(recommended_player, dict):
            player_name = (
                AIAdvisorService._first_text_value(
                    recommended_player,
                    (
                        "display_name",
                        "name",
                        "player_name",
                    ),
                )
            )
            if player_name:
                return f"Keep {player_name} as the pick."

        return "Keep the current Fantasy IQ pick."

    @staticmethod
    def _normalize_required_text(
        value: Any,
        *,
        fallback: str,
    ) -> str:
        normalized = (
            AIAdvisorService._normalize_text_item(
                value
            )
        )
        return normalized or fallback

    @staticmethod
    def _normalize_agreement(
        value: Any,
    ) -> str:
        if isinstance(value, str):
            normalized = (
                value.strip().lower()
                .replace("-", "_")
                .replace(" ", "_")
            )
            if normalized in {
                "agree",
                "disagree",
                "uncertain",
                "not_applicable",
            }:
                return normalized

        return "not_applicable"

    @staticmethod
    def _normalize_confidence(
        value: Any,
    ) -> float:
        try:
            confidence = float(value)
        except (TypeError, ValueError):
            return 0.5

        if confidence > 1 and confidence <= 100:
            confidence = confidence / 100

        return min(
            1.0,
            max(
                0.0,
                confidence,
            ),
        )

    @staticmethod
    def _first_text_value(
        values: dict[str, Any],
        keys: tuple[str, ...],
    ) -> str:
        for key in keys:
            value = values.get(key)
            if isinstance(
                value,
                str,
            ) and value.strip():
                return value.strip()

        return ""

    @staticmethod
    def _normalize_text_list(
        value: Any,
    ) -> list[str]:
        if value is None:
            return []

        if not isinstance(value, list):
            value = [value]

        normalized_items = [
            AIAdvisorService._normalize_text_item(
                item
            )
            for item in value
        ]

        return [
            item
            for item in normalized_items
            if item
        ]

    @staticmethod
    def _normalize_text_item(
        value: Any,
    ) -> str:
        if value is None:
            return ""

        if isinstance(value, str):
            return value.strip()

        if isinstance(value, dict):
            for key in (
                "reason",
                "risk",
                "context",
                "field",
                "summary",
                "text",
                "value",
            ):
                field_value = value.get(key)
                if isinstance(
                    field_value,
                    str,
                ) and field_value.strip():
                    return field_value.strip()

            return json.dumps(
                value,
                sort_keys=True,
                default=str,
            )

        return str(value).strip()

    # ------------------------------------------------------------------
    # COMPACT CONTEXT BUILDERS
    # ------------------------------------------------------------------

    def _compact_player_context(
        self,
        *,
        player_id: str,
        season: int,
        week: int,
        scoring_format: str,
    ) -> dict[str, Any]:
        """
        Build the compact context actually needed by the LLM.

        The Context Engine remains the source of truth, but unnecessary
        metadata is removed before inference to reduce token usage and
        response latency.
        """

        context = (
            self.context.get_player_context(
                player_id=player_id,
                season=season,
                week=week,
                scoring_format=(
                    scoring_format
                ),
            )
        )

        return {
            "player": {
                "player_id": (
                    context.player_id
                ),
                "display_name": (
                    context.display_name
                ),
                "position": (
                    context.position
                ),
                "team": (
                    context.team
                ),
            },

            "current_injury": get_player_injury(player_id, database=self.database),
            "projection": (
                self._compact_projection_context(
                    player_id=player_id,
                    season=season,
                    scoring_format=(
                        scoring_format
                    ),
                )
            ),

            "game": {
                "opponent": (
                    context.game.opponent
                ),
                "home_away": (
                    context.game.home_away
                ),
                "days_rest": (
                    context.game.days_rest
                ),
                "is_division_game": (
                    context.game
                    .is_division_game
                ),
                "spread_line": (
                    context.game.spread_line
                ),
                "total_line": (
                    context.game.total_line
                ),
                "team_moneyline": (
                    context.game
                    .team_moneyline
                ),
                "is_bye_week": (
                    context.game
                    .is_bye_week
                ),
            },

            "venue": {
                "environment": (
                    context.venue.environment
                ),
                "surface": (
                    context.venue.surface
                ),
            },

            "weather": {
                "availability": (
                    context.weather
                    .availability
                ),
                "temperature_f": (
                    context.weather
                    .temperature_f
                ),
                "wind_mph": (
                    context.weather
                    .wind_mph
                ),
                "impact": (
                    context.weather.impact
                ),
            },

            "usage": {
                "games_analyzed": (
                    context.usage
                    .games_analyzed
                ),
                "fantasy_points_per_game": (
                    context.usage
                    .fantasy_points_per_game
                ),
                "attempts_per_game": (
                    context.usage
                    .attempts_per_game
                ),
                "carries_per_game": (
                    context.usage
                    .carries_per_game
                ),
                "targets_per_game": (
                    context.usage
                    .targets_per_game
                ),
                "receptions_per_game": (
                    context.usage
                    .receptions_per_game
                ),
                "target_share": (
                    context.usage
                    .target_share
                ),
                "air_yards_share": (
                    context.usage
                    .air_yards_share
                ),
                "wopr": (
                    context.usage.wopr
                ),
                "recent_three_game_ppg": (
                    context.usage
                    .recent_three_game_ppg
                ),
                "previous_three_game_ppg": (
                    context.usage
                    .previous_three_game_ppg
                ),
                "fantasy_trend": (
                    context.usage
                    .fantasy_trend
                ),
                "workload_trend": (
                    context.usage
                    .workload_trend
                ),
            },

            "defensive_matchup": {
                "opponent": (
                    context.defensive_matchup
                    .opponent
                ),
                "position": (
                    context.defensive_matchup
                    .position
                ),
                "games_analyzed": (
                    context.defensive_matchup
                    .games_analyzed
                ),
                "opponent_points_allowed_per_game": (
                    context.defensive_matchup
                    .opponent_points_allowed_per_game
                ),
                "league_average_points_allowed": (
                    context.defensive_matchup
                    .league_average_points_allowed
                ),
                "difference_from_league_average": (
                    context.defensive_matchup
                    .difference_from_league_average
                ),
                "matchup_rating": (
                    context.defensive_matchup
                    .matchup_rating
                ),
            },

            "availability": (
                context.context_availability
            ),

            "warnings": (
                context.warnings
            ),
        }

    # ------------------------------------------------------------------
    # PLAYER ANALYSIS
    # ------------------------------------------------------------------

    def player_analysis(
        self,
        *,
        player_id: str,
        season: int,
        week: int,
        scoring_format: str,
    ) -> AIAdvisorResponse:
        """Generate contextual AI analysis for one player."""

        player_context = (
            self._compact_player_context(
                player_id=player_id,
                season=season,
                week=week,
                scoring_format=(
                    scoring_format
                ),
            )
        )

        evidence = {
            "task": (
                "player_analysis"
            ),
            "player_context": (
                player_context
            ),
        }

        return self._run(
            evidence
        )

    def news_digest(
        self,
        *,
        news_items: list[dict[str, Any]],
    ) -> AIAdvisorResponse:
        """Generate a compact digest from supplied current news items."""

        evidence = {
            "task": "news_digest",
            "news_items": news_items,
        }

        return self._run(evidence)

    def _compact_projection_context(
        self,
        *,
        player_id: str,
        season: int,
        scoring_format: str,
    ) -> dict[str, Any]:
        """Return projection context separate from historical usage."""
        if not is_2026_ppr_projection_context(
            season=season,
            scoring_format=scoring_format,
        ):
            return {
                "available": False,
                "value_source": "historical",
            }

        projection = fetch_player_projection(
            database=self.database,
            player_id=player_id,
            season=season,
            scoring_format=scoring_format,
        )

        if projection is None:
            return {
                "available": False,
                "value_source": "historical_fallback",
            }

        return {
            "available": (
                projection.projection_available
            ),
            "projected_ppg": (
                projection.projected_ppg
            ),
            "source": projection.source,
            "overall_rank": (
                projection.overall_rank
            ),
            "position_rank": (
                projection.position_rank
            ),
            "tier": projection.tier,
            "adp": projection.adp,
            "adp_difference": (
                projection.adp_difference
            ),
            "previous_season_ppg": (
                projection.previous_season_ppg
            ),
            "value_source": (
                "2026_projection"
                if projection.projection_available
                else "historical_fallback"
            ),
        }

    # ------------------------------------------------------------------
    # DRAFT ANALYSIS
    # ------------------------------------------------------------------

    def draft_analysis(
        self,
        *,
        candidate_player_ids: list[str],
        season: int,
        week: int,
        scoring_format: str,
        league_id: int,
        algorithm_recommendation: dict,
        team_context: dict,
    ) -> AIAdvisorResponse:
        """Generate contextual AI analysis for a draft decision."""

        player_contexts: list[
            dict[str, Any]
        ] = []

        for player_id in (
            candidate_player_ids[:8]
        ):
            try:
                context = (
                    self._compact_player_context(
                        player_id=(
                            player_id
                        ),
                        season=season,
                        week=week,
                        scoring_format=(
                            scoring_format
                        ),
                    )
                )

                player_contexts.append(
                    context
                )

            except ValueError:
                continue

        evidence = {
            "task": (
                "draft_analysis"
            ),
            "league_id": (
                league_id
            ),
            "baseline_recommendation": (
                algorithm_recommendation
            ),
            "team_context": (
                team_context
            ),
            "candidate_contexts": (
                player_contexts
            ),
        }

        response = self._run(
            evidence
        )
        recommendation_verdict = normalize_decision_verdict(
            algorithm_recommendation.get(
                "algorithm_verdict"
            )
        )

        if recommendation_verdict is not None:
            response.decision_metadata = (
                resolve_trade_ai_decision(
                    algorithm_verdict=recommendation_verdict,
                    analysis=response,
                ).to_metadata()
            )

        return response

    # ------------------------------------------------------------------
    # TRADE ANALYSIS
    # ------------------------------------------------------------------

    def trade_analysis(
        self,
        *,
        giving_player_ids: list[str],
        receiving_player_ids: list[str],
        season: int,
        week: int,
        scoring_format: str,
        league_id: int,
        algorithm_analysis: dict,
        team_context: dict,
    ) -> AIAdvisorResponse:
        """Generate contextual AI analysis for a trade."""

        all_ids = list(
            dict.fromkeys(
                giving_player_ids
                + receiving_player_ids
            )
        )

        contexts: list[
            dict[str, Any]
        ] = []

        for player_id in all_ids:
            try:
                context = (
                    self._compact_player_context(
                        player_id=(
                            player_id
                        ),
                        season=season,
                        week=week,
                        scoring_format=(
                            scoring_format
                        ),
                    )
                )

                contexts.append(
                    context
                )

            except ValueError:
                continue

        evidence = {
            "task": (
                "trade_analysis"
            ),
            "league_id": (
                league_id
            ),
            "giving_player_ids": (
                giving_player_ids
            ),
            "receiving_player_ids": (
                receiving_player_ids
            ),
            "baseline_analysis": (
                algorithm_analysis
            ),
            "team_context": (
                team_context
            ),
            "player_contexts": (
                contexts
            ),
        }

        return self._run(
            evidence
        )
