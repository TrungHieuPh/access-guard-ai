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

## Agent, bộ luật, drift 21/12
### Agent điều phối
- LlmPlanner chạy trên LangGraph, RuleBasedPlanner làm dự phòng
- Nhận diện người được nhắc tới, hỏi lại khi trùng tên
- AgentToolbox chỉ tạo nháp, không gửi duyệt hay thực thi
- Trang quản lý agent: bật tắt, model, giới hạn lượt gọi
### Bộ luật có phiên bản
- Luật chuyển sang policies/access-rules.yaml
- Nháp, gửi duyệt, duyệt, từ chối, khôi phục bản cũ
- Người soạn không tự duyệt được, HR Manager duyệt
- Đánh giá ảnh hưởng trước khi luật có hiệu lực
### Giám sát drift
- DriftMonitor quét ghost account và quyền dư
- API GET /alerts, tạo yêu cầu khắc phục từ cảnh báo
- Quét lại một người sau khi duyệt hoặc rollback
### Yêu cầu nhiều người
- Một lần gửi cho nhiều người, duyệt theo nhóm
- Phân trang và tìm kiếm không dấu cho các danh sách
### Frontend
- Màn hình Trợ lý, Agent, Bộ luật, Cảnh báo
- Đa ngôn ngữ vi và en qua next-intl
- 14 test E2E Playwright cho các luồng chính
### Tài liệu
- CLAUDE.md viết lại thành bộ quy tắc dùng chung
- Cập nhật kiến trúc và luồng xử lý
### Kiểm thử
- 219 test pytest pass
### Merge
- PR #1 và PR #2 vào develop

## Lưu trữ PostgreSQL 22/12
### Backend
- STORAGE_BACKEND chọn kho in-memory hoặc PostgreSQL
- SQLAlchemy models và migration alembic đầu tiên
- docker-compose.yml chạy pgvector/pgvector:pg16
- Audit log ghi đồng thời không vỡ chuỗi hash
### Kiểm thử
- 274 test pass trên cả in-memory và PostgreSQL
- Unit test drift: xung đột SoD, baseline, quét lại khi quyền đổi ngoài hệ thống
- Unit test bộ luật: đủ bảng chuyển trạng thái, đánh giá ảnh hưởng khi đổi luật
- 14 test E2E Playwright pass trên cả hai kho
- Mypy sạch toàn bộ app, tests, scripts, migrations
- CI GitHub Actions chạy lint, mypy, migration và test trên PostgreSQL

## RAG bộ luật 22/12
### Backend
- Bảng policy_passages với pgvector (migration 0002)
- Embedding OpenAI text-embedding-3-small, dự phòng tìm theo từ khi không có key
- Index tự dựng lại khi duyệt luật mới hoặc đổi model
- Node retrieve_policy trước explain_risk trong LangGraph
- Công cụ search_policy cho Agent, màn hình Agent hiển thị đoạn tìm được
### Kiểm thử
- 294 test pass trên cả in-memory và PostgreSQL
- Test dùng embedder giả, không gọi OpenAI

## Langflow Local Lab 27/12
### Môi trường tách biệt (langflow-lab/)
- Thêm langflow-lab/docker-compose.yml và langflow-lab/.env.example, không ảnh hưởng apps/api và apps/web
- Hỗ trợ chạy local bằng uv hoặc Docker Compose (cổng 7860, cấu hình LANGFLOW_SUPERUSER_PASSWORD cho Langflow 1.13+)
- Thư mục langflow-lab/flows/ để lưu các flow export dạng JSON
### Tài liệu hướng dẫn (langflow-lab/README.md)
- Dựng flow đầu tiên: Chatbot có System Prompt cho nghiệp vụ ITOPS-19
- Nối Message History (Retrieve) với biến {memory} trong Prompt Template để nhớ hội thoại

## Mục tiêu tiếp theo
### AI
- Đánh giá chất lượng tìm kiếm RAG khi bộ tài liệu lớn hơn
- LangfuseTraceListener (chưa làm)
### Cảnh báo
- DashboardAlertListener (chưa làm, cảnh báo hiện do DriftMonitor tạo)
### Kiểm thử
- Chạy E2E Playwright trong CI
### Dọn dẹp
- Thu hồi OpenAI key từng lộ trong .env.example
