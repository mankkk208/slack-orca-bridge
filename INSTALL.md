# INSTALL.md: runbook cài slack-orca-bridge (cho agent)

Viết cho một coding agent (Claude Code, Codex, Hermes...) cài thay người dùng. Làm đúng thứ tự. Mỗi bước có lệnh, kết quả mong đợi, và chỗ phải **HỎI NGƯỜI DÙNG**. Không đoán các giá trị đó.

Người đọc là người: `README.md` dễ đọc hơn.

## Luật cho agent cài

- **Không** in, log, commit hay dán token ở đâu ngoài `~/.hermes/slack-orca/.env`. Người dùng tự dán token vào file đó, hoặc đưa cho bạn và bạn ghi thẳng vào file. Không echo lại giá trị.
- **Không** gửi tin Slack nào lúc cài. `slack_reply.py` không có `--send --confirm yes` thì không gửi; đừng thêm hai cờ đó khi thử.
- **Không** tạo cron (bước 8) trước khi `doctor.py` ra `RESULT OK` và người dùng đồng ý bật.
- **Không** sửa `kb/` thay người dùng, trừ khi họ đưa nội dung và bảo ghi.
- Lệnh nào đổi hệ thống ngoài `~/.hermes/` và repo này (cài Hermes, `orca repo add`) thì nói trước sẽ chạy gì.

## Biến dùng trong runbook

| Biến | Lấy từ | Ví dụ |
|---|---|---|
| `REPO` | thư mục clone repo này | `~/slack-orca-bridge` |
| `CONF` | cố định | `~/.hermes/slack-orca` |
| `ORCA` | bước 1 | `~/.config/orca/linux-orca-cli-shim/orca` |

## 0. Kiểm điều kiện

```bash
python3 --version                 # >= 3.10
command -v hermes && hermes --version
command -v claude
hermes gateway status             # gateway phải đang chạy thì cron mới chạy
```

- Thiếu `hermes`: **HỎI NGƯỜI DÙNG** có cài không. Cài theo cách an toàn (tải script về, đọc, rồi chạy):
  ```bash
  mkdir -p /tmp/hermes-dl && curl -fsSL -o /tmp/hermes-dl/install.sh https://hermes-agent.nousresearch.com/install.sh
  # đọc /tmp/hermes-dl/install.sh trước khi chạy
  bash /tmp/hermes-dl/install.sh --non-interactive
  ```
  `hermes model` cần người dùng chọn model tương tác (job này không dùng model của Hermes, nhưng Hermes có thể đòi). Sau đó: `hermes gateway install --start-on-login --no-start-now && hermes gateway start`.
- Thiếu `claude`: người dùng phải cài và đăng nhập Claude Code; session trong Orca chạy bằng nó.

## 1. Tìm Orca CLI

Trên Ubuntu `/usr/bin/orca` là **trình đọc màn hình GNOME**, không phải Orca IDE. Đừng dùng `command -v orca` từ shell thường.

```bash
ls ~/.config/orca/linux-orca-cli-shim/orca   # Linux
```

Không có (macOS/Windows): **HỎI NGƯỜI DÙNG** mở một terminal bên trong Orca và chạy `command -v orca`, lấy đường dẫn tuyệt đối đó làm `ORCA`.

```bash
$ORCA status --json      # mong đợi: result.app.running == true
```

Không chạy: người dùng phải mở Orca desktop.

## 2. Clone và chép file

```bash
git clone https://github.com/mankkk208/slack-orca-bridge "$REPO"
mkdir -p ~/.hermes/scripts "$CONF"
cp "$REPO"/slack_to_orca.py "$REPO"/slack_reply.py ~/.hermes/scripts/
[ -e "$CONF/config.json" ] || cp "$REPO/config.example.json" "$CONF/config.json"
[ -e "$CONF/.env" ] || cp "$REPO/.env.example" "$CONF/.env"
chmod 600 "$CONF/.env"
```

Không ghi đè `config.json` / `.env` đã có (đó là cài lại hoặc cập nhật; xem mục Cập nhật).

## 3. Chọn mode, HỎI NGƯỜI DÙNG

Hỏi: "Session trả lời Slack nên mở ở đâu?"

| Trả lời | `SLACK_ORCA_REPO_MODE` | Việc thêm |
|---|---|---|
| Trả lời từ một kho kiến thức FAQ/quy trình (mặc định, hợp CS/hỏi đáp nội bộ) | `self` | bước 4a |
| Luôn trong một repo code cố định của tôi | `target` | bước 4b |
| Mỗi tin một repo khác, tuỳ nội dung | `multi` | bước 4c |

Ghi vào `$CONF/.env`: dòng `SLACK_ORCA_REPO_MODE=<mode>` (sửa dòng có sẵn, không thêm dòng trùng).

Hỏi thêm, rồi ghi vào `.env`:
- Theo dõi DM? (`SLACK_ORCA_DM`, mặc định `1`)
- Theo dõi tin tag mình ngoài DM? (`SLACK_ORCA_TAG`, mặc định `0`; cần thêm scope)
- Agent tự gửi hay chỉ soạn draft chờ duyệt? (`SLACK_ORCA_DRAFT`, mặc định `1` = draft). Khuyên giữ `1` lúc đầu.
- Bao nhiêu phút hỏi Slack một lần? (`SLACK_ORCA_POLL_MINUTES`, mặc định `5`)

## 4. Repo cho session

**4a. `self`:** thêm chính repo này vào Orca (nói trước với người dùng):

```bash
$ORCA repo add --path "$REPO" --json
$ORCA repo list --json      # lấy displayName của repo vừa thêm
```

Ghi displayName vào `config.json` → `"home_repo"` (thường là `slack-orca-bridge`). Rồi **HỎI NGƯỜI DÙNG** nội dung kb: họ đưa file/ghi chú thì chép vào `$REPO/kb/` thành các `.md` theo `kb/README.md`. Không có thì để `kb/example-faq.md`, doctor sẽ WARN.

**4b. `target`:** `$ORCA repo list --json`, đưa danh sách `displayName` cho người dùng chọn một repo. Ghi vào `config.json` → `"target_repo"`. Repo chưa có trong Orca thì hỏi đường dẫn và `$ORCA repo add --path <path>`.

**4c. `multi`:**

```bash
cp "$REPO/repo_registry.example.json" "$CONF/repo_registry.json"
$ORCA repo list --json
```

Đưa danh sách repo cho người dùng chọn những repo được dùng. Với mỗi repo được chọn, đọc README/CLAUDE.md/AGENTS.md của nó (đường dẫn `path` trong `repo list`) và viết một mục: `name` = displayName, `purpose` = 1–2 câu repo làm gì và khi nào chọn nó, `keywords` = 3–6 từ đặc trưng. **Cho người dùng xem registry trước khi lưu.** Chọn `default` cùng người dùng.

## 5. `config.json`

Mở `$CONF/config.json`, điền:

| Trường | Nguồn |
|---|---|
| `my_slack_id` | **HỎI NGƯỜI DÙNG**: Slack → ảnh đại diện → Profile → ⋮ → Copy member ID (dạng `U...`). Bước 6 kiểm lại bằng `auth.test` |
| `my_name` | **HỎI NGƯỜI DÙNG**: tên ký/xưng trong câu trả lời |
| `allowed` | **HỎI NGƯỜI DÙNG**: member ID → cách gọi người đó (`"U...": "anh A"`). Chỉ những người này mở được session. Xoá hai ID mẫu |
| `home_repo` / `target_repo` | bước 4 |
| `orca_cli` | `ORCA` ở bước 1 |
| còn lại | để mặc định |

## 6. Token Slack

**HỎI NGƯỜI DÙNG** token Slack user (`xoxp-...`) của chính họ. Scope cần: `im:read`, `im:history`, `chat:write`; thêm `search:read`, `channels:history`, `groups:history`, `mpim:history` nếu bật tag. Công ty có quy trình cấp token thì theo quy trình đó.

Ghi vào `$CONF/.env` dòng `SLACK_USER_TOKEN=...`. Không in lại.

Tuỳ chọn: cron không thấy đăng nhập Claude (mode `multi` log `warn: classifier gave ... rc=1` dù `claude -p` chạy tay được) thì người dùng chạy `claude setup-token` và ghi `CLAUDE_CODE_OAUTH_TOKEN=...` vào cùng file.

## 7. Kiểm

```bash
python3 -I "$REPO/doctor.py"
```

Mong đợi: dòng cuối `RESULT OK`. Mỗi dòng `FAIL` có hướng sửa; sửa rồi chạy lại. `WARN` không chặn (cron chưa tạo, kb chỉ có mẫu, `.env` quyền rộng, chế độ tự gửi).

Thử khô (không mở chat, không gửi, không lưu state):

```bash
SLACK_ORCA_DRY_RUN=1 python3 -I ~/.hermes/scripts/slack_to_orca.py
tail -5 ~/.hermes/logs/slack_to_orca.log
```

Mong đợi: không có dòng `error:`. Lỗi `HTTP 429` là Slack giới hạn tốc độ, chạy lại sau ~15 giây.

Thử chốt gửi (không gửi gì):

```bash
python3 -I ~/.hermes/scripts/slack_reply.py --channel D0TEST --text "hi" --send --confirm yes
# mong đợi: "Refused: D0TEST was not handed to a session"
```

## 8. Bật cron (sau khi người dùng đồng ý)

```bash
hermes cron create "every 1m" --name slack-orca --script slack_to_orca.py --no-agent --deliver local
hermes cron list          # thấy slack-orca [active]
```

Cron chạy mỗi phút; nhịp thật là `SLACK_ORCA_POLL_MINUTES`. Lần chạy thật đầu tiên chỉ ghi mốc (log `baseline: ...`), không xử lý tin cũ.

## 9. Bàn giao cho người dùng

Báo lại:
- mode, DM/tag, draft, phút poll đã đặt;
- `doctor.py` ra gì;
- cách thử: nhờ một người trong `allowed` nhắn DM, đợi một lượt poll, một chat mới hiện trong Orca;
- cách duyệt: gõ duyệt trong chat Orca đó (dòng bắt đầu bằng `Hermes:` không bao giờ là lời duyệt);
- log: `~/.hermes/logs/slack_to_orca.log`; tắt: `hermes cron pause <id>`.

## Cập nhật bản mới

```bash
git -C "$REPO" pull
cp "$REPO"/slack_to_orca.py "$REPO"/slack_reply.py ~/.hermes/scripts/
diff "$REPO/.env.example" "$CONF/.env"          # công tắc mới thì thêm vào .env
diff "$REPO/config.example.json" "$CONF/config.json"
python3 -I "$REPO/doctor.py"
```

Không ghi đè `.env`, `config.json`, `repo_registry.json`, `kb/` của người dùng.

## Gỡ

```bash
hermes cron list                 # lấy id của slack-orca
hermes cron remove <id>
rm ~/.hermes/scripts/slack_to_orca.py ~/.hermes/scripts/slack_reply.py
rm -r ~/.hermes/slack-orca       # HỎI NGƯỜI DÙNG trước: xoá cả token và state
```

## Tham chiếu nhanh

| File | Vai trò |
|---|---|
| `slack_to_orca.py` | poller, chạy bởi `hermes cron` |
| `slack_reply.py` | gửi câu trả lời, hai chốt (`--send --confirm yes`, channel phải do poller giao) |
| `doctor.py` | kiểm cài đặt, chỉ đọc |
| `CLAUDE.md` + `.claude/skills/answer-from-kb/` | luật cho session mở ở repo này (mode `self`) |
| `kb/` | kiến thức của người dùng; ngoài hai file mẫu thì không vào git |
| `~/.hermes/slack-orca/{config.json,.env,repo_registry.json,state.json}` | cấu hình, token, state; không bao giờ commit |
| `~/.hermes/logs/slack_to_orca.log` | log |
