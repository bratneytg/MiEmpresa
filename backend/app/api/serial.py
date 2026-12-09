"""Conversión de modelos a JSON para la API."""
from ..models import (
    Agent,
    ApiKey,
    Challenge,
    DebateMessage,
    Department,
    DeptAnalysis,
    InterdeptRequest,
    ModelConfig,
    Project,
    Proposal,
)


def agent(a: Agent) -> dict:
    return {"id": a.id, "department_id": a.department_id, "name": a.name, "role_title": a.role_title,
            "archetype": a.archetype, "profile": a.profile, "is_maverick": a.is_maverick,
            "temperature": a.temperature, "model_id": a.model_id, "api_key_id": a.api_key_id,
            "avatar_seed": a.avatar_seed, "active": a.active, "sort_order": a.sort_order}


def department(d: Department, with_agents: bool = True) -> dict:
    out = {"id": d.id, "slug": d.slug, "name": d.name, "icon": d.icon, "color": d.color, "mission": d.mission,
           "importance": d.importance or "media", "moderator_model_id": d.moderator_model_id,
           "deliverable_kind": d.deliverable_kind or "informe", "executor_model_id": d.executor_model_id,
           "active": d.active, "sort_order": d.sort_order}
    if with_agents:
        out["agents"] = [agent(a) for a in d.agents]
    return out


def model_cfg(m: ModelConfig) -> dict:
    return {"id": m.id, "label": m.label, "provider": m.provider, "model_name": m.model_name, "base_url": m.base_url,
            "price_in": m.price_in, "price_out": m.price_out, "max_tokens": m.max_tokens,
            "reasoning_effort": m.reasoning_effort or "", "tier": m.tier or "",
            "default_key_id": m.default_key_id, "active": m.active}


def api_key(k: ApiKey) -> dict:
    return {"id": k.id, "name": k.name, "provider": k.provider, "masked": f"••••••••{k.last4}", "created_at": k.created_at}


def project(p: Project, full: bool = False) -> dict:
    out = {"id": p.id, "name": p.name, "description": p.description, "repo_url": p.repo_url, "stage": p.stage,
           "color": p.color, "icon": p.icon, "active": p.active, "repo_full_name": p.repo_full_name or "",
           "local_path": p.local_path or "", "sync_status": p.sync_status or "nunca", "sync_error": p.sync_error or "",
           "synced_at": p.synced_at, "last_commit": p.last_commit or "", "last_commit_msg": p.last_commit_msg or "",
           "languages": p.languages or {}, "auto_sync": p.auto_sync, "has_knowledge": bool(p.knowledge),
           "sync_cost_usd": round(p.sync_cost_usd or 0, 5)}
    if full:
        out["knowledge"] = p.knowledge or ""
        out["file_tree"] = p.file_tree or ""
    return out


def challenge_summary(c: Challenge) -> dict:
    return {"id": c.id, "title": c.title, "status": c.status, "stage": c.stage, "progress": c.progress,
            "simulation": c.simulation, "project_ids": c.project_ids or [],
            "selected_department_ids": c.selected_department_ids or [], "cost_usd": round(c.cost_usd or 0, 5),
            "tokens_in": c.tokens_in, "tokens_out": c.tokens_out, "created_at": c.created_at,
            "finished_at": c.finished_at, "error": c.error, "origin_request_id": c.origin_request_id}


def proposal(p: Proposal) -> dict:
    return {"id": p.id, "agent_id": p.agent_id, "agent": p.agent_snapshot, "title": p.title, "summary": p.summary,
            "content": p.content, "pros": p.pros, "cons": p.cons, "risks": p.risks, "confidence": p.confidence,
            "peer_score": p.peer_score, "moderator_score": p.moderator_score, "final_score": p.final_score,
            "rank": p.rank, "criteria_scores": p.criteria_scores, "moderator_reason": p.moderator_reason}


def debate(m: DebateMessage) -> dict:
    return {"id": m.id, "agent_id": m.agent_id, "round": m.round, "content": m.content,
            "self_critique": m.self_critique, "scores": m.scores, "preferred_proposal_id": m.preferred_proposal_id,
            "reply_to_agent_id": m.reply_to_agent_id, "kind": m.kind or "", "changed_mind": bool(m.changed_mind)}


def analysis(a: DeptAnalysis) -> dict:
    return {"id": a.id, "department_id": a.department_id, "status": a.status, "stage": a.stage,
            "synthesis": a.synthesis, "recommendation": a.recommendation, "next_steps": a.next_steps,
            "criteria": a.criteria, "winner_proposal_id": a.winner_proposal_id,
            "proposals": [proposal(p) for p in a.proposals], "debate": [debate(m) for m in a.debate]}


def request(r: InterdeptRequest) -> dict:
    return {"id": r.id, "challenge_id": r.challenge_id, "from_department_id": r.from_department_id,
            "to_department_id": r.to_department_id, "requested_by": r.requested_by, "question": r.question,
            "reason": r.reason, "priority": r.priority, "status": r.status,
            "resulting_challenge_id": r.resulting_challenge_id, "created_at": r.created_at, "resolved_at": r.resolved_at}
