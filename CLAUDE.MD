# Engineering Rules & AI Collaboration Guide (`CLAUDE.md`)

Các quy tắc bắt buộc khi viết, review và refactor code áp dụng cho mọi dự án (Backend, Frontend, Full-stack, AI/Data).

---

## 1. Clean Code & Code Quality Rules

### A. Đặt tên (Naming)
- Tên biến, hàm, class phải nói rõ **ý nghĩa nghiệp vụ**, không viết tắt tối nghĩa (`req` -> `user_request`, `chk` -> `permission_checker`).
- Hàm/method bắt đầu bằng động từ rõ ràng: `evaluate_rules()`, `run_dry_run()`, `build_report()`.
- Biến boolean bắt đầu bằng `is_`, `has_`, `can_`, `should_`: `is_active`, `has_conflict`, `can_retry`.

### B. Hàm & Module (Functions & Modules)
- **Ngắn & làm đúng 1 việc:** Mỗi hàm lý tưởng dưới 30–40 dòng, tối đa 3 cấp thụt lề (`if`/`for`). Dùng **early return / guard clause** để giảm lồng nhau.
- **Tách biệt I/O và Logic thuần:** Logic nghiệp vụ, tính toán, kiểm tra điều kiện viết thành hàm thuần (pure function) để dễ unit test mà không cần mock DB/Network.

### C. Zero Hardcoding (Không hardcode text, con số & cấu hình)
- **Con số & Ngưỡng nghiệp vụ (Magic Numbers):** Mọi giới hạn (vd: `max_retry`, `timeout_seconds`, `page_size`, `max_file_size_mb`, `rate_limit`, `token_expiry_minutes`, độ dài min/max của input) phải đưa vào `constants.py` / `constants.ts`, `Enum`, hoặc biến môi trường (`.env`) nếu cần thay đổi theo môi trường (dev/staging/prod).
- **Chuỗi định danh & Trạng thái (Magic Strings):** Trạng thái, vai trò, mã lỗi (`error_code`), tên event, route path, API endpoint, cache key, table/queue name đều phải khai báo bằng `Enum` hoặc constant dùng chung — không gõ tay lặp lại ở nhiều file.
- **Text hiển thị cho người dùng (Backend & Frontend):**
  - *Frontend:* Mọi label, button, placeholder, tooltip, toast, empty state, validation message phải nằm trong file i18n (`messages/<locale>.json`) và gọi qua hook dịch thuật (vd: `useTranslations()`), đồng bộ key giữa các ngôn ngữ. Định dạng ngày giờ, số, tiền tệ qua helper chuẩn theo locale, không dùng `toLocaleString` cứng.
  - *Backend:* Không hardcode câu thông báo lỗi tiếng Việt/tiếng Anh rải rác trong service; trả về `error_code` chuẩn (từ `Enum`) kèm message lấy từ bảng mapping/catalog để Frontend có thể dịch hoặc hiển thị nhất quán.
- **URL, Host, Port & Feature Flags:** Không ghi cứng `http://localhost:8000`, domain, tên bucket hay cờ bật/tắt tính năng trong source code; đọc qua config/settings tập trung và validate ngay khi khởi động app.
- **Ngoại lệ duy nhất được phép:** Các giá trị toán học/cơ bản hiển nhiên theo ngữ cảnh (`0`, `1`, `-1` khi đếm/index), hoặc tên riêng sản phẩm/thương hiệu giữ nguyên không dịch (vẫn nên gom vào 1 object constant như `APP_CONFIG` hoặc `BRAND_LABEL`).

### D. An toàn & Code Quality
- **Type safety bắt buộc:** Python dùng type hints + Pydantic/dataclass đầy đủ; TypeScript bật `strict: true`, không dùng `any`.
- **Xử lý lỗi rõ ràng:** Không dùng `except Exception: pass` / `catch {}` rỗng để nuốt lỗi. Raise domain exception có thông điệp rõ ràng và map thành mã lỗi chuẩn (HTTP status code) ở layer API.
- **Không hardcode secret:** Dùng `.env` kết hợp validator (`pydantic-settings`, `zod` cho `process.env`). Không commit file `.env` chứa giá trị thật.
- **Tách bạch AI/LLM và Logic tất định (Deterministic):** Với các tác vụ có rủi ro, không để LLM tự quyết định các phép tính chính xác, kiểm tra luật cứng hay tự thực thi lệnh thay đổi trạng thái (`state-mutating`). Luôn có kiểm tra quyền (RBAC), validation đầu vào và ghi log kiểm toán (`audit_logs`) cho các thao tác quan trọng.
- **Format & Lint trước khi commit:** Chạy linter/formatter/type-check tương ứng với stack dự án (vd: `ruff` / `black` / `mypy` cho Python; `eslint` / `prettier` / `tsc --noEmit` cho TypeScript).

---

## 2. SOLID Principles (Áp dụng tổng quát)

| Nguyên lý | Quy tắc áp dụng bắt buộc |
|---|---|
| **S — Single Responsibility (SRP)** | Tách bạch rõ layer: `api/controllers` chỉ nhận request & trả response; `services/` xử lý nghiệp vụ; `domain/rules/` chứa logic thuần; `infra/integrations/` lo DB, bên thứ ba, AI; `models/` chỉ định nghĩa schema/DB. |
| **O — Open/Closed (OCP)** | Khi thêm tích hợp/nhà cung cấp/tính năng mới cùng loại, chỉ cần tạo class mới kế thừa abstract base class/interface mà **không sửa** code lõi điều phối. |
| **L — Liskov Substitution (LSP)** | Mọi class con của cùng một interface phải trả về cùng kiểu dữ liệu chuẩn và thay thế cho nhau được mà không làm thay đổi hành vi mong đợi. |
| **I — Interface Segregation (ISP)** | Không gom tất cả method vào 1 interface khổng lồ. Tách rõ các interface nhỏ theo quyền/nhiệm vụ (vd: `Reader` chỉ đọc tách khỏi `Writer` ghi/xóa). |
| **D — Dependency Inversion (DIP)** | Business logic phụ thuộc vào **abstract interface / Protocol**, không phụ thuộc cứng vào SDK/DB cụ thể. Inject dependency qua constructor hoặc DI container. |

---

## 3. 10 Design Patterns Cốt Lõi (Áp dụng khi đúng bài toán)

> *Nguyên tắc:* Chỉ áp dụng khi giảm được độ phức tạp hoặc thực sự cần khả năng mở rộng — tránh over-engineering cho các CRUD đơn giản.

### Nhóm Creational (Khởi tạo)
1. **Factory Pattern:** Chọn và khởi tạo đúng instance theo loại (`type` / `provider`) tại một nơi tập trung.
2. **Singleton Pattern:** Dùng chung 1 instance cho cấu hình (`Settings`), DB engine / connection pool hoặc logger.
3. **Builder Pattern:** Lắp ráp các object báo cáo, query hoặc payload phức tạp qua từng bước rõ ràng.

### Nhóm Structural (Cấu trúc)
4. **Adapter Pattern:** Chuẩn hóa dữ liệu/response khác nhau từ các API/hệ thống bên thứ ba về chung 1 schema nội bộ.
5. **Facade Pattern:** Cung cấp 1 điểm vào đơn giản cho layer API/UI gọi, che giấu sự phối hợp phức tạp giữa DB, service, rule engine và tích hợp ngoài.
6. **Decorator Pattern:** Bọc các hàm để xử lý cross-cutting concerns (logging, đo thời gian, retry, RBAC, audit trail) mà không lặp code.

### Nhóm Behavioral (Hành vi)
7. **Strategy Pattern:** Đóng gói các thuật toán/cách xử lý khác nhau (tính phí, gửi thông báo, tích hợp vendor) để hoán đổi linh hoạt.
8. **Command Pattern:** Đóng gói thao tác thay đổi trạng thái thành object (hỗ trợ `dry_run`, `execute`, `rollback` hoặc hàng đợi).
9. **State Pattern (State Machine):** Kiểm soát chặt chẽ luồng chuyển đổi trạng thái hợp lệ, chặn hành vi nhảy cóc sai quy trình.
10. **Observer Pattern (Event/Hooks):** Phát sự kiện nội bộ khi có thay đổi quan trọng để các listener tự động ghi log, gửi thông báo hoặc bắn telemetry mà không gắn cứng vào luồng chính.

---

## 4. Các Quy Tắc Mở Rộng Cho Mọi Dự Án

### A. Architecture & API Design
- **Stateless & Idempotent:** Các endpoint tạo/cập nhật quan trọng (đặc biệt thanh toán, đồng bộ, job) nên hỗ trợ idempotency key hoặc đảm bảo gọi lại không gây nhân đôi dữ liệu.
- **Chuẩn hóa response & pagination:** Luôn giới hạn phân trang (`limit`/`offset` hoặc cursor) cho API trả danh sách. Thống nhất format lỗi trả về (`code`, `message`, `details`, `request_id`).
- **Validate ở biên (Boundary Validation):** Validate toàn bộ input từ client/external webhook trước khi đi vào business logic.

### B. Database & Migrations
- Không sửa trực tiếp schema trên production hoặc sửa file migration đã chạy. Mọi thay đổi DB đi qua migration tool (Alembic, Prisma, Flyway...).
- Luôn đánh index cho khóa ngoại, cột hay filter/sort và tránh lỗi truy vấn **N+1**.
- Dùng transaction cho các thao tác ghi nhiều bảng có liên quan.

### C. Security & Privacy (OWASP Baseline)
- Chống SQL Injection (dùng ORM/parameterized query), XSS (escape output), CSRF.
- **RBAC / AuthZ ở backend:** Không bao giờ chỉ ẩn nút trên UI để phân quyền.
- Không log dữ liệu nhạy cảm (password, API key, access token, PII đầy đủ).

### D. Testing Strategy
- **Unit test:** Bắt buộc cho logic thuần, rule engine, state machine và các edge case.
- **Integration / API test:** Kiểm tra luồng chính, mã lỗi HTTP, phân quyền và transaction DB.
- **E2E test:** Phủ các luồng người dùng quan trọng nhất.

### E. Observability & Performance
- Dùng **structured logging** (JSON/key-value) kèm `request_id`/`trace_id`, không dùng `print()`/`console.log()` rải rác trong production code.
- Gọi API ngoài hoặc I/O nặng luôn phải có **timeout**, **retry có backoff** (chỉ cho thao tác an toàn) và xử lý fallback rõ ràng.

### F. Git & Quy Trình Làm Việc Với AI Agent
- **Commit nhỏ, rõ nghĩa:** Theo chuẩn Conventional Commits (`feat:`, `fix:`, `refactor:`, `test:`, `docs:`, `chore:`).
- **Đọc trước khi sửa:** Trước khi thay đổi code, đọc các file liên quan, tái sử dụng helper/pattern đã có trong repo thay vì tự viết lại.
- **Giữ thay đổi tối thiểu (Minimal Diff):** Không tự ý sửa format hoặc refactor các file không liên quan đến task hiện tại.
- **Xác nhận khi rủi ro cao:** Không tự ý xóa dữ liệu, chạy lệnh destructive, sửa lịch sử Git (`push --force`) hay cài package lớn khi chưa rõ lý do.
- **Cập nhật tài liệu:** Khi thay đổi API contract, biến môi trường (`.env.example`) hoặc kiến trúc, cập nhật README/docs tương ứng.

---

## 5. Checklist Tự Kiểm Tra Trước Khi Hoàn Thành Mỗi Task
- [ ] Code đã đúng phạm vi task, không sửa lan man sang phần không liên quan chưa?
- [ ] Hàm có ngắn gọn, rõ tên, và không lồng `if` quá 3 cấp chưa?
- [ ] Đã loại bỏ hoàn toàn magic numbers/strings (timeout, limit, status, role, route, error code) và đưa vào `Enum`, `constants` hoặc `.env` chưa?
- [ ] Mọi text hiển thị (cả UI Frontend lẫn message lỗi/notification ở Backend) đã tách ra i18n/catalog thay vì viết cứng trong logic chưa?
- [ ] Có URL, port, secret hay feature flag nào bị ghi cứng trong code thay vì đọc từ config tập trung không?
- [ ] Đã validate input, xử lý lỗi rõ ràng (không nuốt lỗi) và kiểm tra quyền/ghi log cho các thao tác thay đổi trạng thái quan trọng chưa?
- [ ] Đã thêm/chạy test liên quan và pass linter + type-check (`ruff` / `eslint` / `tsc --noEmit`...) chưa?
- [ ] Đã cập nhật `.env.example` / i18n / docs (nếu có thay đổi) chưa?