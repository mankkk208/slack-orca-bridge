# kb/: kiến thức để session trả lời Slack

Session Claude do slack-orca-bridge mở (mode mặc định `SLACK_ORCA_REPO_MODE=self`) chạy trong repo này và trả lời từ thư mục `kb/`, theo skill `.claude/skills/answer-from-kb`.

Bỏ vào đây những gì người ta hay hỏi bạn:

- FAQ nội bộ: câu hỏi → câu trả lời, mỗi chủ đề một file `.md`.
- Quy trình: các bước xử lý một loại việc, ai duyệt, link tới công cụ.
- Danh bạ "hỏi ai": việc X thì hỏi người nào, channel nào.
- Link tài liệu gốc (Notion, Google Docs, help center): ghi link kèm 1–2 câu tóm tắt; session không đăng nhập được các nơi đó.

Cách viết để session tìm và trả lời đúng:

- Tên file nói chủ đề: `refund.md`, `ca-dem.md`, `shopify-app-install.md`.
- Mỗi mục bắt đầu bằng câu hỏi như người ta thật sự hỏi, rồi câu trả lời ngắn.
- Ghi ngày cập nhật cho thông tin hay đổi (giá, chính sách, lịch).
- Không để password, token, API key, dữ liệu khách ở đây; session có thể trích kb vào tin Slack.

Mọi file trong `kb/` trừ `README.md` và `example-faq.md` đã nằm trong `.gitignore`, nên kb của bạn không bị push lên repo public. Muốn đồng bộ kb giữa các máy hay chia sẻ cho team thì để `kb/` là một repo private riêng (git clone vào đúng chỗ này) hoặc symlink tới thư mục đó.
