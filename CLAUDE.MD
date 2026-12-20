# Engineering Rules — ITOPS-19 (AI Agent Onboarding/Offboarding)

Các quy tắc bắt buộc khi viết, review và refactor code trong cả `apps/api/` (Python/FastAPI) và `apps/web/` (TypeScript/Next.js).

---

## 1. Clean Code & Code Quality Rules

### A. Đặt tên (Naming)
- Tên biến, hàm, class phải nói rõ **ý nghĩa nghiệp vụ**, không viết tắt tối nghĩa (`req` -> `access_request`, `chk` -> `sod_conflict_checker`).
- Hàm/method bắt đầu bằng động từ rõ ràng: `evaluate_sod_conflicts()`, `run_dry_run()`, `build_blast_radius()`.
- Biến boolean bắt đầu bằng `is_`, `has_`, `can_`, `should_`: `is_active`, `has_sod_conflict`, `can_rollback`.

### B. Hàm & Module (Functions & Modules)
- **Ngắn & làm đúng 1 việc:** Mỗi hàm lý tưởng dưới 30–40 dòng, tối đa 3 cấp thụt lề (`if`/`for`). Dùng **early return / guard clause** để giảm lồng nhau.
- **Không dùng Magic Numbers / Strings:** Mọi trạng thái (`DRAFT`, `DRY_RUN`, `PENDING_HITL`, `EXECUTED`, `ROLLED_BACK`), vai trò (`HR_MANAGER`, `IT_ADMIN`), hệ thống (`GOOGLE_WORKSPACE`, `GITHUB`, `JIRA`, `ERP`) phải dùng `Enum` hoặc constant.
- **Tách biệt I/O và Logic thuần:** Logic kiểm tra SoD, tính Diff, tính Blast Radius viết thành hàm thuần (pure function) để dễ unit test bằng `pytest`.

### C. An toàn & Code Quality
- **Type safety bắt buộc:** Python dùng type hints + Pydantic schemas đầy đủ; TypeScript bật `strict: true`, không dùng `any`.
- **Xử lý lỗi rõ ràng:** Không dùng `except Exception: pass` nuốt lỗi. Raise domain exception có thông điệp rõ ràng và map thành HTTP status code chuẩn ở layer API.
- **Không hardcode secret:** Dùng `.env` và `pydantic-settings` / `process.env`.
- **Tách bạch AI và Rule Engine:** Không để LLM tự quyết định xung đột SoD, tính toán Diff hay tự gọi lệnh `state-mutating`. Mọi thao tác `execute` / `rollback` phải kiểm tra quyền `IT_ADMIN` và ghi `audit_logs`.
- **Format & Lint trước khi commit:** Python dùng `ruff`; Frontend dùng `eslint` + `tsc --noEmit`.

---

## 2. SOLID Principles (Áp dụng thực tế trong ITOPS-19)

| Nguyên lý | Quy tắc áp dụng bắt buộc |
|---|---|
| **S — Single Responsibility (SRP)** | Tách bạch rõ layer: `api/` chỉ nhận request & trả response; `services/` xử lý nghiệp vụ; `rule_engine/` chỉ check luật SoD/Drift; `ai/` chỉ lo RAG/LangGraph/Explainer; `models/` chỉ định nghĩa DB. |
| **O — Open/Closed (OCP)** | Khi thêm hệ thống mock mới (vd: `Slack`, `AWS IAM`), chỉ cần tạo class provisioner mới kế thừa `BaseProvisioner` mà **không sửa** code core của `CommandExecutor`. |
| **L — Liskov Substitution (LSP)** | Mọi class con của `BaseProvisioner` (`GwsProvisioner`, `GitHubProvisioner`, `JiraProvisioner`, `ErpProvisioner`) phải trả về cùng kiểu dữ liệu chuẩn và thay thế cho nhau được mà không gây lỗi. |
| **I — Interface Segregation (ISP)** | Không gom tất cả method vào 1 interface khổng lồ. Tách rõ quyền chỉ đọc (`AccountReader`: `list_accounts`, `get_diff`) và quyền thay đổi trạng thái (`AccountWriter`: `grant`, `revoke`, `rollback`). |
| **D — Dependency Inversion (DIP)** | `LangGraph` nodes và `CommandExecutor` phụ thuộc vào **abstract interface** (hoặc Protocol), không phụ thuộc cứng vào implementation cụ thể của PostgreSQL hay OpenAI SDK. Inject dependency qua FastAPI `Depends(...)` hoặc constructor. |

---

## 3. 10 Design Patterns Bắt Buộc Áp Dụng (hoặc Sẵn Sàng Mở Rộng)

### Nhóm Creational (Khởi tạo)
1. **Factory Pattern (`ProvisionerFactory`)**
   - *Vị trí:* `apps/api/app/services/provisioners/factory.py`
   - *Dùng để:* Nhận `system_type` (`GOOGLE_WORKSPACE`, `GITHUB`, `JIRA`, `ERP`) và trả về đúng instance provisioner tương ứng.
2. **Singleton Pattern (Settings & DB Engine)**
   - *Vị trí:* `apps/api/app/core/config.py`, `database.py`
   - *Dùng để:* Dùng chung 1 instance cấu hình (`@lru_cache def get_settings()`) và 1 SQLAlchemy async engine / connection pool cho toàn bộ ứng dụng.
3. **Builder Pattern (`DryRunReportBuilder`)**
   - *Vị trí:* `apps/api/app/services/commands/report_builder.py`
   - *Dùng để:* Lắp ráp từng phần kết quả Dry-run (bảng Diff Trước → Sau, danh sách Blast Radius, cảnh báo SoD, tóm tắt rủi ro từ AI) thành object báo cáo hoàn chỉnh.

### Nhóm Structural (Cấu trúc)
4. **Adapter Pattern (`SystemAccountAdapter`)**
   - *Vị trí:* `apps/api/app/services/provisioners/`
   - *Dùng để:* Chuẩn hóa response khác nhau từ 4 hệ thống mock (Google Workspace, GitHub, Jira, ERP) về chung 1 format `AccountPermissionSchema` nội bộ.
5. **Facade Pattern (`ProvisioningFacade`)**
   - *Vị trí:* `apps/api/app/services/provisioning_facade.py`
   - *Dùng để:* Cung cấp 1 điểm vào đơn giản (`submit_request()`, `preview_dry_run()`, `approve_and_execute()`, `rollback_request()`) cho API route gọi, che giấu sự phức tạp giữa DB, Rule Engine, AI Explainer và Provisioners.
6. **Decorator Pattern (Audit Logging & RBAC)**
   - *Vị trí:* `apps/api/app/core/decorators.py` (hoặc FastAPI dependency wrapper)
   - *Dùng để:* Bọc các lệnh `state-mutating` để tự động kiểm tra quyền `IT_ADMIN`, đo thời gian chạy và ghi bản ghi vào `audit_logs` mà không lặp lại code log ở từng hàm.

### Nhóm Behavioral (Hành vi)
7. **Strategy Pattern (`BaseProvisioner` & `ProvisioningStrategy`)**
   - *Vị trí:* `apps/api/app/services/provisioners/`
   - *Dùng để:* Đóng gói cách cấp/thu hồi quyền riêng biệt của từng hệ thống (`GwsProvisioner`, `GitHubProvisioner`, `JiraProvisioner`, `ErpProvisioner`).
8. **Command Pattern (`ProvisioningCommand`)**
   - *Vị trí:* `apps/api/app/services/commands/`
   - *Dùng để:* Đóng gói mọi thao tác thay đổi quyền thành command object có 3 method chuẩn: `dry_run()`, `execute()`, và `rollback()` (dùng snapshot DB để hoàn tác).
9. **State Pattern (`AccessRequestStateMachine`)**
   - *Vị trí:* `apps/api/app/services/commands/state_machine.py`
   - *Dùng để:* Kiểm soát chặt chẽ chuyển đổi trạng thái hợp lệ:
     `DRAFT` → `DRY_RUN` → `PENDING_HITL` → `EXECUTED` / `REJECTED` → `ROLLED_BACK`.
     Chặn mọi hành vi nhảy cóc (ví dụ: không thể `EXECUTE` trực tiếp từ `DRAFT`).
10. **Observer Pattern (`AuditEventPublisher` / `NotificationHooks`)**
    - *Vị trí:* `apps/api/app/services/events/`
    - *Dùng để:* Khi một yêu cầu đổi trạng thái hoặc phát hiện `SoD Conflict` / `Ghost Account`, phát sự kiện nội bộ để các listener tự động ghi `audit_logs`, tạo cảnh báo trên Dashboard và gửi trace lên `Langfuse`.

---

## 4. Checklist Tự Kiểm Tra Trước Khi Hoàn Thành Mỗi Task
- [ ] Có tuân thủ phân vai **AI (RAG/Giải thích) vs Rule Engine (Code thuần)** không?
- [ ] Mọi thao tác `execute`/`rollback` đều có `HITL`, check quyền `IT_ADMIN`, lưu snapshot và ghi `audit_logs` chưa?
- [ ] Code đã pass `ruff` (BE) / `eslint` & `tsc --noEmit` (FE) chưa?
- [ ] Hàm có ngắn gọn, rõ tên, dùng `Enum` thay vì magic string, và không lồng `if` quá 3 cấp chưa?