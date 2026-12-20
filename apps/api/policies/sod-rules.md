# Quy tắc Phân tách Nhiệm vụ (Segregation of Duties)

Mã chính sách: POL-SOD-01 · Phiên bản: 1.0 · Chủ sở hữu: Internal Audit

Rule Engine kiểm tra các quy tắc dưới đây một cách **xác định** (deterministic) trên tập quyền *sau khi* áp dụng yêu cầu. AI chỉ dùng tài liệu này để **giải thích** vì sao một xung đột nguy hiểm; AI không quyết định có xung đột hay không.

## SOD-001: Tạo hóa đơn và duyệt thanh toán

- **Xung đột:** ERP `AP: Create Vendor Invoice` + ERP `AP: Approve Payment`
- **Mức độ:** CRITICAL
- **Rủi ro:** Một người có thể tự tạo hóa đơn nhà cung cấp giả rồi tự duyệt chi tiền, không ai khác kiểm soát. Đây là kịch bản gian lận thanh toán kinh điển.
- **Xử lý:** Chặn thực thi. Chỉ được ngoại lệ khi có phê duyệt bằng văn bản của CFO và kiểm soát bù trừ (đối soát hàng tuần bởi người thứ ba).

## SOD-002: Sửa hồ sơ nhân sự và chạy lương

- **Xung đột:** ERP `HR: Employee Record Edit` + ERP `Payroll: Run/Edit`
- **Mức độ:** CRITICAL
- **Rủi ro:** Có thể tạo "nhân viên ma" hoặc sửa mức lương rồi tự chạy bảng lương.
- **Xử lý:** Chặn thực thi.

## SOD-003: Viết code và tự duyệt lên production

- **Xung đột:** GitHub `Write` trên repo sản phẩm + GitHub quyền bypass branch protection / tự approve PR của chính mình trên `main`
- **Mức độ:** HIGH
- **Rủi ro:** Code chưa được người khác review có thể đi thẳng lên production (rủi ro bảo mật, rủi ro chuỗi cung ứng).
- **Xử lý:** Cảnh báo; IT_ADMIN phải xác nhận branch protection yêu cầu tối thiểu 1 reviewer khác.

## SOD-004: Quản trị người dùng và quyền nghiệp vụ tài chính

- **Xung đột:** ERP `User Admin` + bất kỳ quyền ERP `AP:*` hoặc `GL:*` có ghi
- **Mức độ:** CRITICAL
- **Rủi ro:** Người quản trị có thể tự cấp thêm quyền tài chính cho mình hoặc cho tài khoản khác rồi giao dịch.
- **Xử lý:** Chặn thực thi.

## SOD-005: Quản trị Workspace và dữ liệu HR mật

- **Xung đột:** Google Workspace `Admin Console (Super Admin)` + Shared Drive `HR-Confidential`
- **Mức độ:** MEDIUM
- **Rủi ro:** Tập trung quá nhiều quyền truy cập dữ liệu cá nhân nhạy cảm vào một người.
- **Xử lý:** Cảnh báo; cần lý do nghiệp vụ.

## Xung đột phát sinh do chuyển bộ phận

Phần lớn xung đột SoD xảy ra khi nhân sự **chuyển bộ phận** mà quyền cũ chưa bị thu hồi. Ví dụ: Accountant (có `Create Vendor Invoice`) được thăng chức Finance Manager (nhận `Approve Payment`) → vi phạm SOD-001 nếu quyền cũ không được thu hồi trong cùng yêu cầu. Dry-run phải hiển thị rõ dòng `- Thu hồi` cho quyền cũ.
