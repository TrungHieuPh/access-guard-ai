# Clean Code, SOLID và Design Patterns trong apps/api

## Clean Code
### Đặt tên theo nghiệp vụ
- evaluate_sod_conflicts()
- compute_permission_diff()
- build_blast_radius()
- has_blocking_sod_conflict()
- is_audit_chain_intact()
### Không magic string
- core/enums.py
  - Role, RequestStatus, RequestEvent
  - SystemType, RequestType, ChangeAction
  - Severity, ImpactKind, DriftKind
  - AuditAction, AuditOutcome
### Hàm thuần cho logic
- services/rule_engine/sod.py
- services/rule_engine/diff.py
- services/rule_engine/blast_radius.py
- services/rule_engine/role_baseline.py
- services/events/audit_chain.py
### Lỗi rõ ràng
- core/exceptions.py
  - DomainError
  - InvalidRequestError, NotFoundError
  - PermissionDeniedError
  - InvalidStateTransitionError
  - SodConflictBlockedError
- api/errors.py map lỗi sang HTTP 400, 403, 404, 409
### Không hardcode secret
- core/config.py đọc .env qua pydantic-settings
- .env.example chỉ chứa placeholder
### Kiểm tra chất lượng
- ruff
- pytest 30 test
- eslint và tsc --noEmit cho FE

## SOLID
### S: Single Responsibility
- api/ chỉ nhận request, trả response
- services/provisioning_facade.py điều phối nghiệp vụ
- services/rule_engine/ chỉ kiểm luật
- services/ai/ chỉ giải thích rủi ro
### O: Open/Closed
- Thêm hệ thống mới bằng class con của InMemoryProvisioner
- Đăng ký qua ProvisionerFactory.register()
- Không sửa AccessChangeCommand
### L: Liskov Substitution
- GwsProvisioner, GitHubProvisioner, JiraProvisioner, ErpProvisioner
- Cùng trả AccountPermissionSchema
- tests/test_provisioners.py chạy cùng bộ test cho cả 4 class
### I: Interface Segregation
- services/provisioners/base.py
  - AccountReader: đọc quyền
  - AccountWriter: grant, revoke, rollback
### D: Dependency Inversion
- services/repositories/__init__.py
  - DirectoryRepository
  - AccessRequestRepository
  - SnapshotRepository
  - AuditLogRepository
- services/ai/risk_explainer.py: RiskExplainer Protocol
- api/deps.py inject qua Depends và ServiceContainer

## Creational
### Factory
- services/provisioners/factory.py
- ProvisionerFactory.create(system_type)
### Singleton
- core/config.py: get_settings() với lru_cache
- core/database.py: build_engine, một engine cho cả app trong services/storage.py
### Builder
- services/commands/report_builder.py
- DryRunReportBuilder
  - with_changes
  - with_blast_radius
  - with_sod_violations
  - with_ai_explanation
  - build

## Structural
### Adapter
- services/provisioners/adapter.py
- SystemAccountAdapter chuẩn hóa dữ liệu 4 hệ thống về AccountPermissionSchema
### Facade
- services/provisioning_facade.py
- ProvisioningFacade
  - create_request
  - preview_dry_run
  - submit_request
  - approve_and_execute
  - reject_request
  - rollback_request
### Decorator
- core/decorators.py
- audited_admin_action
  - Kiểm quyền IT_ADMIN
  - Ghi audit log SUCCEEDED, DENIED hoặc FAILED

## Behavioral
### Strategy
- services/provisioners/base.py: BaseProvisioner
- services/provisioners/mock_base.py: InMemoryProvisioner
- gws.py, github.py, jira.py, erp.py
### Command
- services/commands/base.py: ProvisioningCommand
- services/commands/access_change.py: AccessChangeCommand
  - execute trả snapshot
  - rollback từ snapshot
### State
- services/commands/state_machine.py
- AccessRequestStateMachine
  - Bảng chuyển trạng thái hợp lệ
  - Chặn nhảy cóc bằng InvalidStateTransitionError
### Observer
- services/events/publisher.py: AuditEventPublisher, EventListener
- services/events/listeners.py
  - AuditLogListener: đã chạy
  - DashboardAlertListener: chưa làm
  - LangfuseTraceListener: chưa làm
