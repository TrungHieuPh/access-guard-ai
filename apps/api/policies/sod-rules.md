# Quy tắc Phân tách Nhiệm vụ (Segregation of Duties)

Mã chính sách: POL-SOD-01 · Phiên bản: 1.0 · Chủ sở hữu: Internal Audit

Rule Engine kiểm tra các quy tắc dưới đây một cách **xác định** (deterministic) trên tập quyền *sau khi* áp dụng yêu cầu. AI chỉ dùng tài liệu này để **giải thích** vì sao một xung đột nguy hiểm; AI không quyết định có xung đột hay không.

> File này mô tả bộ luật gốc (`access-rules.yaml`); sửa bộ luật gốc thì sửa cả hai. Luật đang hiệu lực xem và sửa ở màn hình Bộ luật.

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

## SOD-006: Quản lý nhà cung cấp và tạo hóa đơn

- **Xung đột:** ERP `Vendor: Vendor Master Edit` + ERP `AP: Create Vendor Invoice`
- **Mức độ:** HIGH
- **Rủi ro:** Có thể lập nhà cung cấp khống rồi tự nhập hóa đơn cho nhà cung cấp đó.
- **Xử lý:** Cảnh báo. Giữ việc nhập nhà cung cấp ở bộ phận mua hàng và việc nhập hóa đơn ở kế toán.

## SOD-007: Quản lý nhà cung cấp và duyệt thanh toán

- **Xung đột:** ERP `Vendor: Vendor Master Edit` + ERP `AP: Approve Payment`
- **Mức độ:** CRITICAL
- **Rủi ro:** Có thể đổi số tài khoản ngân hàng của nhà cung cấp rồi tự duyệt chi tiền vào tài khoản đó.
- **Xử lý:** Chặn thực thi. Thu hồi Vendor Master Edit trước khi cấp Approve Payment.

## SOD-008: Tạo và duyệt đơn mua hàng

- **Xung đột:** ERP `PO: Create Purchase Order` + ERP `PO: Approve Purchase Order`
- **Mức độ:** HIGH
- **Rủi ro:** Một người có thể tự đặt mua rồi tự duyệt, bỏ qua bước so sánh giá và kiểm tra ngân sách.
- **Xử lý:** Cảnh báo. Thu hồi Create Purchase Order khi nhận quyền duyệt; bàn giao đơn đang mở cho người khác.

## SOD-009: Ghi và duyệt bút toán sổ cái

- **Xung đột:** ERP `GL: Post Journal` + ERP `GL: Approve Journal`
- **Mức độ:** CRITICAL
- **Rủi ro:** Có thể tự ghi bút toán sai rồi tự duyệt, làm sai lệch báo cáo tài chính.
- **Xử lý:** Chặn thực thi. Tách người ghi bút toán và người duyệt bút toán.

## SOD-010: Chạy lương và duyệt bảng lương

- **Xung đột:** ERP `Payroll: Run/Edit` + ERP `Payroll: Approve Payroll`
- **Mức độ:** CRITICAL
- **Rủi ro:** Có thể tự sửa số tiền trong bảng lương rồi tự duyệt chi lương.
- **Xử lý:** Chặn thực thi. Người chạy lương không được giữ Approve Payroll; giao việc duyệt cho kế toán trưởng.

## SOD-011: Viết code sản phẩm và triển khai production

- **Xung đột:** GitHub `Team engineering: Write` + GitHub `Production environment: Deploy`
- **Mức độ:** HIGH
- **Rủi ro:** Một người có thể đưa thay đổi của chính mình lên production mà không ai kiểm tra.
- **Xử lý:** Cảnh báo. Thu hồi Write trên team engineering, hoặc bắt buộc người khác duyệt mỗi lần triển khai.

## SOD-012: Kiểm toán nội bộ và giao dịch tài chính

- **Xung đột:** ERP `Audit Trail: View` + bất kỳ quyền ERP `AP:*` hoặc `GL:*`, trừ `View Reports`
- **Mức độ:** HIGH
- **Rủi ro:** Kiểm toán viên mất tính độc lập nếu phải kiểm tra giao dịch do chính mình thực hiện.
- **Xử lý:** Cảnh báo. Thu hồi mọi quyền ghi hoặc duyệt trong AP và GL trước khi nhận vai trò kiểm toán.

## Xung đột phát sinh do chuyển bộ phận

Phần lớn xung đột SoD xảy ra khi nhân sự **chuyển bộ phận** mà quyền cũ chưa bị thu hồi. Ví dụ: Accountant (có `Create Vendor Invoice`) được thăng chức Finance Manager (nhận `Approve Payment`) → vi phạm SOD-001 nếu quyền cũ không được thu hồi trong cùng yêu cầu. Dry-run phải hiển thị rõ dòng `- Thu hồi` cho quyền cũ.
