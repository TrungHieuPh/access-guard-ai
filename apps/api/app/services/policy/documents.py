"""The policy documents the agent reads. Rules are written out from the version in force, so they are never stale."""

from collections.abc import Callable, Mapping

from app.core.enums import PolicyDocument
from app.schemas.policy import AccessPolicy
from app.services.ai.policy_loader import read_policy_text
from app.services.rule_engine.policy_changes import describe_entitlement, describe_matcher


def _render_sod_rules(policy: AccessPolicy) -> str:
    sections = [
        f"## {rule.rule_id} · {rule.title}\n"
        f"- Mức độ: {rule.severity}\n"
        f"- Không được cùng có: {describe_matcher(rule.first)} VÀ {describe_matcher(rule.second)}\n"
        f"- Rủi ro: {rule.risk}\n"
        f"- Cách xử lý: {rule.remediation}"
        for rule in policy.sod_rules
        if rule.is_enabled
    ]
    return "\n\n".join([f"# Luật phân tách nhiệm vụ (SoD), phiên bản {policy.version}", *sections])


def _render_role_access(policy: AccessPolicy) -> str:
    sections = [
        "\n".join(
            [f"## {baseline.department} / {baseline.title}"]
            + [f"- {item.system}, {item.resource}: {item.permission}" for item in baseline.permissions]
        )
        for baseline in policy.role_baselines
        if baseline.is_enabled
    ]
    high_risk = [f"- {describe_entitlement(item)}" for item in policy.high_risk_entitlements if item.is_enabled]
    header = f"# Gói quyền chuẩn theo vai trò, phiên bản {policy.version}"
    return "\n\n".join([header, *sections, "\n".join(["## Quyền nhạy cảm", *high_risk])])


_RENDERERS: Mapping[PolicyDocument, Callable[[AccessPolicy], str]] = {
    PolicyDocument.SOD_RULES: _render_sod_rules,
    PolicyDocument.ROLE_ACCESS: _render_role_access,
}


def read_policy_document(document: PolicyDocument, policy: AccessPolicy) -> str:
    render = _RENDERERS.get(document)
    return render(policy) if render else read_policy_text(document)
