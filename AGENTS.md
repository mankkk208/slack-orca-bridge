# AGENTS.md

Repo: slack-orca-bridge. Slack DM/tag → session Claude trong Orca → trả lời lại Slack, chạy bằng `hermes cron`.

- **Được nhờ cài / cập nhật / gỡ:** làm theo `INSTALL.md` từng bước, chạy `python3 -I doctor.py` để kiểm. Giá trị ghi "HỎI NGƯỜI DÙNG" thì hỏi, không đoán.
- **Session mở từ Slack** (tin đầu bắt đầu bằng `Hermes: Slack DM mới từ ...` hoặc `Hermes: ... tag ...`): làm theo `CLAUDE.md` và skill `.claude/skills/answer-from-kb/SKILL.md`.
- **Sửa code:** `slack_to_orca.py` (poller), `slack_reply.py` (gửi, có chốt), `doctor.py` (kiểm, chỉ đọc). Chỉ dùng thư viện chuẩn Python 3.10+. Repo public: không commit token, ID Slack thật, `config.json`, `.env`, `state.json`, nội dung `kb/` ngoài hai file mẫu.
