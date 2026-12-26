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
### Quy ước cho API trả danh sách
- Tham số limit (mặc định 20, tối đa 100), offset, search
- Trả về items, total, limit, offset
- Tìm không phân biệt hoa thường, dấu, thứ tự từ
- Áp dụng cho /employees, /requests, /alerts, /audit-logs, /agent/runs, /policy/versions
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
- POST /requests/batch/submit (gửi duyệt nhiều yêu cầu)
- POST /requests/batch/approve (chỉ IT_ADMIN, từ chối yêu cầu có xung đột SoD)
- Mỗi yêu cầu trong nhóm có kết quả và audit riêng, một yêu cầu lỗi không chặn yêu cầu khác
### audit_logs.py
- GET /audit-logs
### alerts.py
- GET /alerts, kèm summary đếm cảnh báo chưa xử lý của toàn công ty
- POST /alerts/{id}/remediate (tạo yêu cầu thu hồi ở DRAFT)
### agent.py
- GET /agent
- PUT /agent/configuration (chỉ IT_ADMIN)
- GET /agent/runs
- POST /agent/runs
- POST /agent/runs/{run_id}/items/{position}/resolve (bổ sung thông tin cho một người, chỉ người tạo lượt chạy hoặc IT_ADMIN)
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
### Ghi đồng thời
- append_next nối bản ghi mới vào bản cuối trong một bước
- PostgreSQL khóa pg_advisory_xact_lock, prev_hash là UNIQUE

## 7. AI Risk Explainer
### Đầu vào
- Kết quả SoD và blast radius từ Rule Engine
- Rủi ro, cách xử lý lấy từ luật đang hiệu lực
- Các đoạn chính sách do node retrieve_policy tìm (mục 11); không có đoạn nào thì dùng cả offboarding-checklist.md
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
### Yêu cầu cho nhiều người
- Một câu có thể nhắc nhiều người, mỗi người một vai trò mới riêng
- Mỗi người thành một dòng kết quả và một DRAFT riêng, có dry-run riêng
- Code đối chiếu danh sách người trong câu, không để LLM bỏ sót ai
- Quá số người tối đa thì yêu cầu chia nhỏ
### Trùng tên
- Mã nhân sự hoặc email quyết định trước
- Sau đó dùng phòng ban, chức danh có trong câu và loại người không hợp lệ
- Vẫn còn nhiều người thì hỏi lại, agent không tự đoán
### Bổ sung ngay trên bảng
- Chọn người, vai trò hoặc loại yêu cầu cho dòng còn thiếu
- Các dòng đã ổn gửi duyệt được trước
### AgentToolbox
- 6 công cụ chỉ đọc
- Không có công cụ gửi duyệt, thực thi, từ chối, rollback
### LlmPlanner và RuleBasedPlanner
- Không có key hoặc LLM lỗi thì dùng RuleBasedPlanner
### Quản lý
- Bật tắt, model, giới hạn lượt gọi, số người tối đa mỗi lần gửi (mặc định 10), công cụ
- Ghi audit UPDATE_AGENT, RUN_AGENT và RESOLVE_AGENT_ITEM

## 9. Giám sát quyền lệch (DriftMonitor)
### scan
- Quét toàn bộ nhân viên khi khởi động và khi bộ luật mới có hiệu lực
### scan_employee
- Quét lại đúng một người sau khi duyệt hoặc rollback yêu cầu của người đó
- Quyền bị sửa ngoài ứng dụng của người khác chỉ được phát hiện ở lần quét toàn bộ kế tiếp
### Đo hiệu năng
- Chạy trong apps/api: python -m scripts.benchmark_scale --employees 4000 100000

## 10. Lưu trữ (services/storage.py)
### build_stores
- STORAGE_BACKEND=memory: kho in-memory, dữ liệu từ seed.py, bộ luật trong file
- STORAGE_BACKEND=postgres: kho trong services/repositories/sql
- Facade và service chỉ thấy Protocol, không đổi khi chuyển kho
### PostgreSQL
- docker-compose.yml: image pgvector/pgvector:pg16, cổng 5433
- Bảng trong models/tables.py, migration trong apps/api/migrations
- Mỗi bản ghi lưu JSONB document, thêm cột để lọc và sắp xếp
- Tìm kiếm qua cột search_key, index GIN pg_trgm
- Mã REQ, ALT, RUN cấp bằng sequence
- Chỉ một phiên bản luật ACTIVE nhờ unique index có điều kiện
### Khởi động
- container.start: nạp bộ luật, seed nhân viên khi bảng trống
- container.stop: đóng engine
### Kiểm thử
- Mặc định chạy in-memory
- TEST_DATABASE_URL trỏ tới itops_test thì toàn bộ test chạy trên PostgreSQL
- Test tự chọn kho, không đọc STORAGE_BACKEND trong .env
- E2E_DATABASE_URL: Playwright reset database rồi chạy E2E trên PostgreSQL
- scripts/reset_database.py chỉ nhận database có tên chứa test hoặc e2e
### CI (.github/workflows/api.yml)
- ruff, mypy, alembic check
- pytest trên in-memory và trên PostgreSQL (service pgvector/pgvector:pg16)

## 11. RAG bộ luật (services/policy/search.py)
### Cắt đoạn
- passages.py: mỗi mục ## là một đoạn, mục ### mang thêm tên mục cha
- Đoạn lấy từ bộ luật đang hiệu lực, cả 3 tài liệu
### Index
- Bảng policy_passages (migration 0002), cột embedding kiểu vector của pgvector
- Fingerprint = băm các đoạn + tên model embedding
- Mỗi lần tìm: fingerprint khác thì dựng lại index (duyệt luật mới, đổi model)
- In-memory dùng InMemoryPolicyPassageIndex, cùng Protocol PolicyPassageIndex
### Tìm kiếm
- Có OPENAI_API_KEY: embedding text-embedding-3-small, xếp theo cosine
- Không có key hoặc OpenAI lỗi: tìm theo từ, bỏ dấu, khớp nguyên từ
- Embedding lỗi thì 5 phút sau mới thử lại, không làm chậm mọi lần tìm
### Dùng ở đâu
- LangGraph: route on findings -> retrieve_policy -> explain_risk -> HITL
- LLM nhận các đoạn liên quan thay cho toàn bộ checklist, trích dẫn thêm nguồn đoạn
- Agent có công cụ search_policy (chỉ đọc)
- RAG chỉ giúp giải thích và trích dẫn; quyết định vẫn do Rule Engine và người duyệt
