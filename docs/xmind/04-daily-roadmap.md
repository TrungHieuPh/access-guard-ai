# Tiến độ ITOPS-19 từ 18/12

## Xmind Top-down
### Đã làm
- Sơ đồ tổng quan bài toán, actors, luồng chính
### 20/12
- Tạo thư mục docs/xmind
- 4 sơ đồ markdown import được vào Xmind

## Clean Code, SOLID, Design Patterns
### Đã làm
- Chốt quy tắc trong CLAUDE.md
- 10 design pattern bắt buộc
### Áp dụng vào code
- Đủ 10 pattern có mặt trong apps/api
- Observer mới chạy AuditLogListener, 2 listener còn lại chưa làm

## Nghiên cứu sản phẩm ITOPS-19
### Đã làm
- Luồng onboarding, chuyển vị trí, offboarding
- Rủi ro chính: SoD, ghost account, drift
- Nguyên tắc HITL: AI giải thích, người duyệt
### Policy
- sod-rules.md
- role-access.md
- offboarding-checklist.md

## Triển khai MVP 20/12
### Backend
- Rule engine: SoD, diff, blast radius, baseline
- Mock 4 hệ thống và dữ liệu mẫu
- Facade, state machine, command có rollback
- Audit log chuỗi hash, kiểm quyền IT_ADMIN
- AI giải thích rủi ro có bản dự phòng
- 30 test pytest pass, ruff sạch
### Frontend
- Nối API thật, tắt mock
- UI theo bộ shadcn và font Beacon
- Nút xanh dương, không gradient
- Phân trang, placeholder, màn hình trống
- eslint và tsc sạch
### Thay secret trong .env.example bằng placeholder

## Mục tiêu tiếp theo
### Lưu trữ
- PostgreSQL, SQLAlchemy models, alembic
- Thay kho in-memory, giữ nguyên facade
### Cảnh báo
- detect_access_drift cho ghost account và drift
- API /alerts
- DashboardAlertListener
### AI
- load_policies đưa policy vào pgvector
- LangGraph workflow dừng ở HITL
- LangfuseTraceListener
### Dọn dẹp
- Thu hồi OpenAI key từng lộ trong .env.example
- Commit lần đầu
