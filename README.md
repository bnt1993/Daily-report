# Daily Report 3.0

Ứng dụng quản lý công việc hằng ngày chạy ngoại tuyến bằng Python 3 và Tkinter, không cần thư viện pip cho chức năng cơ bản; xuất XLSX cần openpyxl.

## Khởi động

```bash
python daily_checklist.py
```

Trên Windows có thể dùng `py daily_checklist.py`. Nếu đóng gói EXE, cần đóng gói lại từ mã nguồn mới.

## Chức năng

- Tổng quan 5 chỉ số và thanh tiến độ theo ngày.
- Thêm, sửa, xóa, đổi trạng thái; quản lý mẫu lặp lại và chuyển việc chưa hoàn thành từ ngày trước.
- Chọn ngày bất kỳ, tìm kiếm tiếng Việt có dấu hoặc không dấu, lọc kết hợp trạng thái và ưu tiên.
- Nhấn tiêu đề cột để sắp xếp; nhấn chuột phải để thao tác nhanh.
- Xuất toàn bộ công việc của ngày đang xem sang CSV UTF-8 BOM (mở bằng Excel).
- Ctrl+N: nhập việc; Ctrl+F: tìm kiếm; F2: sửa việc; Delete: xóa việc đã chọn (có xác nhận).

## Dữ liệu và sao lưu

Định dạng `daily_checklist.json` cũ được giữ nguyên. File nằm cạnh mã nguồn hoặc EXE.
Sao lưu file này trước khi cập nhật. Ứng dụng lưu qua file tạm rồi thay thế file chính, giữ bản trước đó tại `daily_checklist.json.bak`. Nếu JSON không đọc được, ứng dụng dừng thay vì ghi đè dữ liệu.
Nếu cần phục hồi, đóng ứng dụng, sao lưu cả hai file rồi chép bản .bak hợp lệ thành daily_checklist.json.
Không chạy đồng thời nhiều phiên bản trên cùng file dữ liệu.

## Kiểm thử

```bash
python -m py_compile daily_checklist.py
python -m unittest -v test_daily_checklist
```

Gói ZIP cũ trong repo chưa được đóng gói lại; hãy dùng file Python mới trên nhánh V3.

## V3
- Chế độ sáng/tối lưu trong cài đặt.
- Chọn công việc rồi bấm Nhóm / Hạn để đặt nhóm và thời hạn.
- Nhắc đến hạn mỗi phút khi ứng dụng đang mở; không chạy nền khi đóng.
- Báo cáo ngày/tuần/tháng, biểu đồ tỷ lệ hoàn thành, nhấn đúp ngày để mở checklist, sao chép nội dung báo cáo.
- Xuất XLSX: cài `python -m pip install openpyxl` nếu chạy mã nguồn.
- GitHub Actions > Build Windows EXE > Artifacts > DailyReport-V3-Windows. Giải nén EXE và đặt cạnh JSON cũ. EXE không yêu cầu cài Python.
- Chưa ký số EXE; kiểm tra chính sách máy công ty trước khi sử dụng.
