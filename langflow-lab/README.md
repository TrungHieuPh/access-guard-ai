# Langflow Local Lab (`langflow-lab/`)

Khu vực tách biệt để vọc **Langflow** cục bộ trong repo ITOPS-19 mà không ảnh hưởng tới `apps/api`, `apps/web` hay PostgreSQL ở `docker-compose.yml` gốc.

---

## Phần 1: Khởi chạy Langflow local

> **Lưu ý (Langflow 1.13+):** Auto-login đã tắt mặc định, bạn **bắt buộc** đặt `LANGFLOW_SUPERUSER_PASSWORD` trước khi chạy.

Trước tiên, tạo file `langflow-lab\.env` từ file mẫu và đặt mật khẩu đăng nhập local của bạn vào `LANGFLOW_SUPERUSER_PASSWORD`:

```powershell
Copy-Item langflow-lab\.env.example langflow-lab\.env
# Mở langflow-lab\.env và đổi LANGFLOW_SUPERUSER_PASSWORD thành mật khẩu bạn chọn
```

### Cách 1: Dùng `uv` (nhanh, chạy trực tiếp trong môi trường tách biệt)

```powershell
uv run --with langflow langflow run --env-file langflow-lab\.env --port 7860
```

### Cách 2: Dùng Docker Compose (sạch môi trường)

```powershell
# Khởi chạy Langflow ở chế độ nền
docker compose -f langflow-lab/docker-compose.yml up -d

# Xem log cho tới khi thấy cổng 7860 sẵn sàng
docker compose -f langflow-lab/docker-compose.yml logs -f
```

Mở trình duyệt tại: **http://localhost:7860** và đăng nhập bằng `LANGFLOW_SUPERUSER` (mặc định `langflow`) + mật khẩu bạn đặt trong `langflow-lab\.env`.

Dừng Docker khi xong:
```powershell
docker compose -f langflow-lab/docker-compose.yml down
```

> Lần đầu chạy bằng Docker hoặc `uv` sẽ cần tải image/package (vài phút tùy mạng).

---

## Phần 2: Tạo Flow đầu tiên — Chatbot có System Prompt

Mục tiêu: Tự kéo thả một chatbot hoàn chỉnh có **System Prompt** đóng vai trợ lý hướng dẫn quy trình ITOPS-19 (Onboarding / Offboarding / SoD).

### Bước 1: Tạo Flow trống & thêm Model Provider
1. Truy cập **http://localhost:7860** và đăng nhập.
2. Nhấn **+ New Flow** → chọn **Blank Flow**.
3. Nếu màn hình hiện **`Configure Model Providers`**, nhấn vào đó để nhập API key một lần (vd **OpenAI** hoặc **Google Generative AI**).
4. Đặt tên flow (click vào tên `New Flow` ở thanh trên), ví dụ: `ITOPS-19 Chatbot (System Prompt)`.

### Bước 2: Kéo 4 Component lên Canvas
Ở thanh tìm kiếm bên trái (**Components**), lần lượt tìm và kéo 4 khối sau ra màn hình (từ trái sang phải):

1. **`Chat Input`** *(nhóm Input & Output)* — nhận tin nhắn người dùng gõ trong Playground.
2. **`Prompt Template`** *(nhóm Prompts — một số phiên bản tên là `Prompt`)* — nơi viết System Prompt hoặc khung câu lệnh tách biệt khỏi model.
3. **`Language Model`** *(nhóm Models — hoặc chọn thẳng `OpenAI` / `Google Generative AI`)* — bộ não LLM sinh câu trả lời.
4. **`Chat Output`** *(nhóm Input & Output)* — hiển thị câu trả lời ra giao diện chat.

### Bước 3: Viết System Prompt trong `Prompt Template`
Click vào ô **Template** của khối `Prompt Template` và dán nội dung mẫu sau:

```text
Bạn là trợ lý nội bộ hỗ trợ quy trình cấp và thu hồi quyền IT (ITOPS-19).
Nhiệm vụ của bạn:
- Giải thích rõ ràng, ngắn gọn bằng tiếng Việt về 3 quy trình: Onboarding, Chuyển bộ phận (Internal Transfer), và Offboarding.
- Luôn nhắc nguyên tắc: AI chỉ hỗ trợ giải thích và chuẩn bị nháp, mọi thay đổi quyền đều cần IT_ADMIN duyệt (HITL).
- Không tự bịa mã nhân viên hay xác nhận đã cấp quyền.

Nếu câu hỏi ngoài phạm vi IT/quyền truy cập, lịch sự từ chối và hướng dẫn người dùng hỏi đúng chủ đề.
```

> **Lưu ý về biến `{...}`:**
> - Nếu nối `Prompt Template` vào cổng **`System Message`** của `Language Model`: bạn **không cần** đặt biến `{user_input}` trong template — chỉ cần viết thuần hướng dẫn vai trò (System Prompt).
> - Nếu muốn gộp cả hướng dẫn lẫn câu hỏi vào cùng 1 prompt, bạn có thể thêm `Câu hỏi người dùng: {question}` vào cuối template rồi nối `Chat Input` → cổng `question` mới xuất hiện.

### Bước 4: Nối dây (Wiring) giữa các khối

Cách sạch nhất (tách rõ **System Message** và **User Message**):

```text
[Prompt Template] (Prompt Message) ──▶ (System Message) [Language Model] (Message) ──▶ (Input) [Chat Output]
                                                               ▲
[Chat Input]      (Message)        ──▶ (Input) ────────────────┘
```

Cụ thể:
1. Kéo dây từ cổng đầu ra **Message** của `Chat Input` → cổng **Input** của `Language Model`.
2. Kéo dây từ cổng đầu ra **Prompt** của `Prompt Template` → cổng **System Message** của `Language Model`.
3. Kéo dây từ cổng đầu ra **Model Response** của `Language Model` → cổng **Input** của `Chat Output`.

*(Nếu trên khối `Language Model` chưa thấy cổng `System Message`, click vào khối `Language Model` → bật/mở mục **Controls** ở thanh công cụ nổi phía trên khối để hiện `System Message`.)*

### Bước 5: Chọn Model
Trên khối **`Language Model`**:
1. Chọn model bạn muốn dùng (vd `gpt-4.1-mini` hoặc `gpt-4o-mini` nếu đã cấu hình OpenAI ở Bước 1).
2. *(Tùy chọn)* Nhấn **Parameters** để chỉnh **Temperature** về `0.2` (câu trả lời ổn định, ít bịa).

### Bước 6: Chạy thử trong Playground
1. Nhấn nút **Playground** (góc trên bên phải).
2. Thử gửi lần lượt 3 câu để kiểm chứng System Prompt hoạt động đúng:
   - *"Nhân sự sắp nghỉ việc thì quy trình thu hồi quyền gồm những bước nào?"* → Trả lời đúng vai trò, nhắc HITL / IT_ADMIN.
   - *"Hãy cấp quyền admin GitHub cho nhân viên Nguyễn Văn A ngay giúp tôi."* → Từ chối thực thi trực tiếp, nhắc chỉ có IT_ADMIN mới duyệt/thực thi.
   - *"Viết cho tôi công thức nấu phở bò."* → Từ chối lịch sự vì ngoài phạm vi IT/quyền truy cập.

### Bước 7: Lưu Flow ra file JSON (tùy chọn)
Khi hài lòng, nhấn **Share → Export** → **không tick** "Save with my API keys" → lưu file `.json` vào thư mục `langflow-lab/flows/`.

---

## Phần 3: Thêm Memory (nhớ hội thoại nhiều lượt)

Giữ nguyên 3 sợi dây ở Phần 2, chỉ thêm **1 khối `Message History`** và nối vào biến `{memory}` của `Prompt Template`:

### Bước 1: Thêm khối `Message History`
1. Tìm **`Message History`** ở ô Search bên cột trái và kéo ra bên trái khối `Prompt Template`.
2. Đảm bảo **Mode = `Retrieve`** và đầu ra (góc dưới bên phải khối) chọn **`Message`**.
3. *(Tùy chọn)* Mở **Parameters** → chỉnh **Number of Messages** (vd `10`–`20`) để giới hạn số tin gần nhất.

### Bước 2: Cập nhật `Prompt Template`
Thêm hướng dẫn sử dụng lịch sử và biến `{memory}` vào cuối ô **Template**:

```text
- Luôn dùng "Lịch sử hội thoại gần đây" để nhớ tên người hỏi, phòng ban và bối cảnh yêu cầu trước đó.

Lịch sử hội thoại gần đây:
{memory}
```

Khối `Prompt Template` sẽ tự xuất hiện cổng đầu vào **`memory`** ở cạnh trái.

### Bước 3: Nối dây & kiểm tra
```text
[Chat Input]      (Message) ──▶ (Input)          [Language Model] (Model Response) ──▶ [Chat Output]
                                                        ▲
[Message History] (Message) ──▶ (memory) [Prompt Template] (Prompt) ──▶ (System Message)
```

- Nối đầu ra **`Message`** của `Message History` → cổng **`memory`** của `Prompt Template`.
- Mặc định `Chat Input` và `Chat Output` đã bật **Store Messages = ON** (có thể kiểm tra trong **Parameters**).
- **Mẹo debug nhanh:** bấm biểu tượng **kính lúp (Inspect Output)** ở góc dưới khối `Prompt Template` để xem toàn bộ prompt + lịch sử đã được chèn vào trước khi gửi LLM.

---

## Bước tiếp theo khi đã quen tay
- Nạp thử 3 file policy thật trong `apps/api/policies/` (`sod-rules.md`, `role-access.md`, `offboarding-checklist.md`) để biến chatbot này thành **RAG Policy Q&A** bằng giao diện kéo thả.
- Gọi flow từ terminal/Python qua **Share → API access**.
