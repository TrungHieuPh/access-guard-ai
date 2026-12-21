# Luồng xử lý End-to-End

## 1. Frontend apps/web
### Màn hình
- login/page.tsx
- requests/page.tsx
- requests/new/page.tsx
- requests/[id]/request-detail.tsx
- requests/[id]/action-bar.tsx
- audit-logs/page.tsx
- alerts/page.tsx
- assistant/page.tsx (gửi yêu cầu bằng lời cho agent)
- agent/page.tsx (quản lý agent: cấu hình, lịch sử chạy)
- policy/page.tsx (bộ luật: soạn bản nháp, xem ảnh hưởng, duyệt, lịch sử phiên bản)
### Gọi API
- lib/api.ts dùng axios kèm Bearer token
- lib/session.ts lưu phiên đăng nhập
- lib/types.ts là hợp đồng dữ liệu với BE
### Hiển thị dry-run
- components/dry-run/diff-table.tsx
- components/dry-run/sod-alert.tsx
- components/dry-run/blast-radius.tsx
- components/dry-run/ai-explanation.tsx

## 2. API Routes apps/api/app/api
### auth.py
- POST /auth/login
### directory.py
- GET /roles
- GET /employees
### requests.py
- GET /requests
- POST /requests
- GET /requests/{id}
- POST /requests/{id}/dry-run
- POST /requests/{id}/submit
- POST /requests/{id}/approve
- POST /requests/{id}/reject
- POST /requests/{id}/rollback
### audit_logs.py
- GET /audit-logs
### agent.py
- GET /agent
- PUT /agent/configuration (chỉ IT_ADMIN)
- GET /agent/runs
- POST /agent/runs
### policy.py
- GET /policy
- GET /policy/versions
- GET /policy/versions/{number}
- GET /policy/versions/{number}/impact
- PUT /policy/draft (chỉ IT_ADMIN)
- POST /policy/versions/{number}/submit, withdraw, discard, restore (chỉ IT_ADMIN)
- POST /policy/versions/{number}/approve, reject (HR_MANAGER hoặc IT_ADMIN không tham gia soạn)
### deps.py
- get_current_actor giải mã JWT
- get_provisioning_facade
### errors.py
- Lỗi domain thành mã HTTP

## 3. ProvisioningFacade
### create_request
- Tạo DRAFT
### preview_dry_run
- Lập kế hoạch đổi quyền
- Gọi Rule Engine
- Gọi AI Risk Explainer
- Lưu kết quả, chuyển DRY_RUN
### submit_request
- Chuyển PENDING_HITL
### approve_and_execute
- Chỉ IT_ADMIN
- Kiểm lại SoD, chặn CRITICAL
- Chạy command, lưu snapshot
### reject_request
- Chỉ IT_ADMIN
### rollback_request
- Chỉ IT_ADMIN
- Khôi phục từ snapshot
### AccessRequestStateMachine
- Kiểm mọi bước chuyển trạng thái

## 4. Rule Engine
### policies/access-rules.yaml
- Phiên bản 1 của luật SoD, baseline vai trò, quyền nhạy cảm
- Từ phiên bản 2: sửa ở màn hình Bộ luật, lưu trong POLICY_STORE_DIR
- Sai cấu trúc thì API không khởi động
### role_baseline.py
- resolve_target_permissions
- annotate_planned_changes
### diff.py
- compute_permission_diff
- Kết quả ADD, KEEP, REVOKE
### sod.py
- evaluate_sod_conflicts
- Bộ luật gốc có 18 vai trò và SOD-001 đến SOD-012
- CRITICAL chặn thực thi
### blast_radius.py
- build_blast_radius
- Repo, PR, ticket, drive, lịch, chứng từ ERP

### policy_changes.py và policy_impact.py
- So hai phiên bản, tính nhân viên và vai trò bị ảnh hưởng
### Vòng đời một phiên bản
- DRAFT, PENDING_APPROVAL, ACTIVE; mỗi lúc chỉ một bản đang mở
- Người soạn không được tự duyệt; duyệt xong có hiệu lực ngay
- Lấy lại bản cũ cũng tạo bản nháp mới và phải duyệt
- Agent chỉ đọc luật đang hiệu lực, không sửa được

## 5. Provisioners
### ProvisionerFactory
- create theo SystemType
### 4 hệ thống mock
- GwsProvisioner
- GitHubProvisioner
- JiraProvisioner
- ErpProvisioner
### MockSystemStore
- Kho quyền in-memory, dữ liệu từ seed.py
### AccessChangeCommand
- execute: chụp snapshot rồi grant, revoke
- rollback: trả về snapshot

## 6. Audit Log Hash-Chain
### Nguồn sự kiện
- audited_admin_action cho thao tác IT_ADMIN
- Facade ghi CREATE_REQUEST, RUN_DRY_RUN, SUBMIT_FOR_APPROVAL
### AuditEventPublisher
- Phát DomainEvent
### AuditLogListener
- build_audit_log nối hash bản ghi trước
- Bản ghi đầu dùng GENESIS_HASH
### Kiểm tra
- is_audit_chain_intact phát hiện sửa hoặc xóa bản ghi

## 7. AI Risk Explainer
### Đầu vào
- Kết quả SoD và blast radius từ Rule Engine
- Rủi ro, cách xử lý lấy từ luật đang hiệu lực; offboarding-checklist.md
### LlmRiskExplainer
- gpt-4o-mini, structured output
- Timeout 12 giây, thử lại 1 lần
### TemplateRiskExplainer
- Dùng khi không có key hoặc LLM lỗi
- Không chặn dry-run
### Đầu ra AiExplanationSchema
- Tóm tắt rủi ro
- Trích dẫn policy
- Gợi ý bàn giao

## 8. Agent điều phối
### AgentService
- Nhận yêu cầu bằng lời, nhiều nhất chỉ tạo DRAFT
- Kiểm và mô phỏng lại mọi đề xuất bằng Rule Engine
- Gặp SoD CRITICAL do giữ quyền cũ thì bỏ phần đó, chạy lại dry-run
### AgentToolbox
- 6 công cụ chỉ đọc
- Không có công cụ gửi duyệt, thực thi, từ chối, rollback
### LlmPlanner và RuleBasedPlanner
- Không có key hoặc LLM lỗi thì dùng RuleBasedPlanner
### Quản lý
- Bật tắt, model, giới hạn lượt gọi, công cụ
- Ghi audit UPDATE_AGENT và RUN_AGENT
