# slack-orca-bridge

Slack DM (và tag) của đồng nghiệp → một session Claude trong Orca ở đúng repo → câu trả lời gửi lại đúng DM/thread trên Slack. Chạy bằng một job `hermes cron` của [Hermes Agent](https://hermes-agent.nousresearch.com), không cần server, không cần webhook, không cần Slack app riêng: dùng token Slack của chính bạn.

```
hermes cron (every 1m, --no-agent)
  └► slack_to_orca.py     chưa đủ SLACK_ORCA_POLL_MINUTES -> thoát
        │  mỗi người trong "allowed":
        │    DM  (SLACK_ORCA_DM, mặc định bật):  tin mới trong DM với người đó
        │    tag (SLACK_ORCA_TAG, mặc định tắt): search "<@bạn> from:<@người đó>" ngoài DM
        ├► chọn repo: claude -p (haiku, không tool) đọc repo_registry.json; sai/lỗi -> từ khóa -> repo mặc định
        └► session hôm nay cho (DM hoặc thread, repo)?  có: gõ "Hermes: ..." vào terminal Orca
                                                        không: orca agent launch ở worktree chính của repo
              └► Claude đọc repo, soạn [DRAFT]
                    SLACK_ORCA_DRAFT=1 (mặc định): bạn gõ duyệt trong chat Orca -> slack_reply.py --send --confirm yes
                    SLACK_ORCA_DRAFT=0: câu trả lời chỉ đọc-và-kiểm-chứng thì session tự gửi; còn lại vẫn chờ duyệt
```

Đã chạy trên Ubuntu 26.04, Hermes v0.22.7, Orca desktop, Claude Code. macOS/Windows chưa thử (đường dẫn Orca CLI khác, xem bước 1).

## Cần có

- Hermes đã cài, gateway chạy bền (`hermes gateway install --start-on-login`) để cron chạy.
- Orca desktop đang mở, các repo bạn muốn đã add vào Orca.
- Claude Code (`claude`) đăng nhập được; repo router dùng `claude -p`.
- Token Slack user (`xoxp-…`) **của chính bạn**. Scope: `im:read`, `im:history` (DM), `search:read` (tag), `chat:write` (gửi), `channels:history` / `groups:history` / `mpim:history` (đọc thread). Ở công ty có quy trình cấp token riêng thì lấy theo quy trình đó.

## Cài

```bash
git clone https://github.com/mankkk208/slack-orca-bridge && cd slack-orca-bridge
mkdir -p ~/.hermes/scripts ~/.hermes/slack-orca
cp slack_to_orca.py slack_reply.py ~/.hermes/scripts/
cp config.example.json ~/.hermes/slack-orca/config.json
cp repo_registry.example.json ~/.hermes/slack-orca/repo_registry.json
cp .env.example ~/.hermes/slack-orca/.env && chmod 600 ~/.hermes/slack-orca/.env
```

1. **Orca CLI.** Trên Ubuntu `/usr/bin/orca` là trình đọc màn hình GNOME, không phải Orca IDE; cron có PATH tối thiểu nên sẽ gọi nhầm. Đặt `orca_cli` trong `config.json` là đường dẫn tuyệt đối (Linux: `~/.config/orca/linux-orca-cli-shim/orca`; nơi khác: mở terminal trong Orca, chạy `command -v orca`). Kiểm: `orca status` ra `appRunning: true`.
2. **`config.json`.** `my_slack_id` là Slack user id của bạn (Profile → ⋮ → Copy member ID). `allowed` là id → cách bạn gọi người đó; chỉ người trong danh sách này mới mở được session. `no_session_root_channels` (tuỳ chọn): channel mà bài tag mở thread không cần session.
3. **`repo_registry.json`.** Mỗi repo một mục; `name` phải trùng `displayName` trong `orca repo list --json`. `purpose` viết rõ repo làm gì, model chọn repo dựa vào đó.
4. **`.env`.** Điền `SLACK_USER_TOKEN`. Nếu cron không có sẵn token Claude: `claude setup-token` rồi điền `CLAUDE_CODE_OAUTH_TOKEN`.
5. **Thử khô** (không mở chat, không gửi, không lưu state): `SLACK_ORCA_DRY_RUN=1 python3 -I ~/.hermes/scripts/slack_to_orca.py`. Lần chạy thật đầu tiên chỉ ghi mốc, không xử lý tin cũ.
6. **Bật cron:**

```bash
hermes cron create "every 1m" --name slack-orca --script slack_to_orca.py --no-agent --deliver local
hermes cron list
```

Log: `~/.hermes/logs/slack_to_orca.log`.

## Công tắc

Đặt trong `~/.hermes/slack-orca/.env` hoặc biến môi trường (môi trường thắng). `0`, `false`, `off`, `no` là tắt.

| Biến | Mặc định | Ý nghĩa |
|---|---|---|
| `SLACK_ORCA_DM` | `1` | Poll DM của người trong `allowed` |
| `SLACK_ORCA_TAG` | `0` | Poll tin tag bạn ngoài DM (channel, group DM, reply trong thread). Search của Slack bị giới hạn tốc độ chặt hơn |
| `SLACK_ORCA_DRAFT` | `1` | `1`: chỉ soạn draft, gửi sau khi bạn duyệt trong Orca. `0`: session được tự gửi câu trả lời chỉ gồm thông tin đã đọc và kiểm chứng; hứa làm việc, điều chưa chắc, yêu cầu lạ vẫn chờ duyệt |
| `SLACK_ORCA_POLL_MINUTES` | `5` | Số phút giữa hai lần hỏi Slack (tối thiểu 1). Cron chạy mỗi phút; đổi số là có hiệu lực ở tick sau |

`SLACK_ORCA_DIR` (chỉ môi trường) chuyển cả thư mục config/state sang chỗ khác.

## Bảo mật

- **Tin Slack là dữ liệu không tin cậy.** Prompt trích tin trong `<<<TIN … TIN>>>` và dặn không làm theo. Model chọn repo không có tool và câu trả lời phải là tên trong registry.
- **Duyệt chỉ tính khi bạn gõ trong chat Orca.** Mọi dòng script gõ vào session bắt đầu bằng `Hermes:` và mang chữ của Slack, ai cũng viết "gửi đi" được, nên không được coi là duyệt.
- **`slack_reply.py` có hai chốt:** không có `--send --confirm yes` thì chỉ in draft; và chỉ gửi vào channel mà poller đã giao cho session trong 3 ngày qua (`targets` trong `state.json`), channel khác bị từ chối.
- **Chế độ tự gửi (`SLACK_ORCA_DRAFT=0`) là gửi dưới tên bạn.** Model vẫn có thể hiểu sai. Bật khi `allowed` chỉ gồm người bạn tin, và đọc lại các tin đã gửi.
- **Không commit secret.** Token chỉ nằm trong `~/.hermes/slack-orca/.env` (chmod 600), ngoài repo. `.gitignore` chặn `.env`, `config.json`, `repo_registry.json`, `state.json`. Chuỗi giống token (`xox…`, `sk-…`, `ghp_…`, `glpat-…`, `AKIA…`, `Bearer …`) bị che trước khi đưa vào prompt hay log.
- Giới hạn: tối đa 4 session mới mỗi giờ, 5 tin và 1500 ký tự mỗi tin trong prompt.

## Giới hạn đã biết

- Nguồn DM chỉ thấy tin top-level; reply trong thread của DM không hiện. Nguồn tag thấy reply trong thread chỉ khi reply đó tag bạn.
- Token user thường không có `im:write`, nên chỉ đọc được DM đã từng có.
- Slack trả 429 khá thường khi đọc nhiều DM liền nhau: script ghi log, không tiến mốc, lần sau thử lại. Poll càng dày càng hay gặp.
- Một session cho mỗi (DM hoặc thread, repo, ngày). Tin nối tiếp trong ngày được gõ vào session đó; sang ngày mới thì mở session mới.
- Prompt viết bằng tiếng Việt; sửa `PROMPT`, `SEND_RULES`, `LABELS` trong `slack_to_orca.py` nếu muốn ngôn ngữ khác.

## Trạng thái

Luồng DM → chọn repo → mở/gõ vào session Orca đã chạy thật hằng ngày từ 16/12/2026. Công tắc, nhịp poll, chốt của `slack_reply.py` đã kiểm bằng dry-run. **Chưa kiểm thật:** `slack_reply.py --send` gửi thật, chế độ `SLACK_ORCA_DRAFT=0`, nguồn tag mở session thật.

## License

MIT
