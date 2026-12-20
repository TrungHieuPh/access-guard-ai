# docs/xmind

Sơ đồ tư duy và tổng hợp báo cáo của ITOPS-19, viết dạng outline Markdown để import thẳng vào Xmind.

## Cách import

1. Mở Xmind, chọn File → Import → Markdown.
2. Chọn một file `.md` trong thư mục này.
3. Xmind tạo sơ đồ mới: `#` là chủ đề trung tâm, `##` là nhánh chính, `###` và các dòng `- ` là nhánh con.
4. Đổi layout ở bảng Format (Structure) nếu cần.

## Layout gợi ý

| File | Nội dung | Layout |
|---|---|---|
| 01-project-overview.md | Tổng quan dự án | Org Chart (top-down) |
| 02-clean-code-solid-patterns.md | Clean Code, SOLID, pattern gắn với file | Logic Chart (sang phải) |
| 03-architecture-and-flow.md | Luồng E2E từ FE đến AI | Logic Chart (sang phải), nhánh đánh số theo thứ tự |
| 04-daily-roadmap.md | Tiến độ đã report | Logic Chart hoặc Timeline |

## Quy ước khi sửa

- Chỉ dùng `#`, `##`, `###` và `- ` thụt lề 2 dấu cách.
- Mỗi nhánh một ý ngắn, không viết đoạn văn, không dùng bảng.
- Chỉ ghi tên file, class, hàm có thật trong repo. Phần chưa làm ghi rõ "chưa làm" hoặc đưa vào "Phase sau".
- Thêm mục mới vào 04-daily-roadmap.md sau mỗi lần report.
