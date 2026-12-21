"""Words shared by backend-written text: product names, and how a rule without a limit is read."""

from app.core.enums import SystemType

SYSTEM_LABELS: dict[SystemType, str] = {
    SystemType.GOOGLE_WORKSPACE: "Google Workspace",
    SystemType.GITHUB: "GitHub",
    SystemType.JIRA: "Jira",
    SystemType.ERP: "ERP",
}

ANY_RESOURCE_LABEL = "mọi tài nguyên"
ANY_PERMISSION_LABEL = "mọi quyền"
