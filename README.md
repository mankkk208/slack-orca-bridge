# slack-orca-bridge

Slack DM (và tag) của đồng nghiệp → một session Claude trong Orca trả lời từ kho kiến thức `kb/` của bạn (hoặc từ đúng repo code liên quan) → câu trả lời gửi lại đúng DM/thread trên Slack. Chạy bằng một job `hermes cron` của [Hermes Agent](https://hermes-agent.nousresearch.com), không cần server, không cần webhook, không cần Slack app riêng: dùng token Slack của chính bạn.

```
hermes cron (every 1m, --no-agent)
  └► slack_to_orca.py     chưa đủ SLACK_ORCA_POLL_MINUTES -> thoát
        │  mỗi người trong "allowed":
        │    DM  (SLACK_ORCA_DM, mặc định bật):  tin mới trong DM với người đó
        │    tag (SLACK_ORCA_TAG, mặc định tắt): search "<@bạn> from:<@người đó>" ngoài DM
        ├► chọn repo theo SLACK_ORCA_REPO_MODE (mỗi lúc một mode):
        │     self   (mặc định): repo này (home_repo), session trả lời từ kb/
        │     target: luôn là target_repo trong config, session trả lời từ code/docs repo đó
        │     multi:  claude -p (haiku, không tool) đọc repo_registry.json; sai/lỗi -> từ khóa -> repo mặc định
        └► session hôm nay cho (DM hoặc thread, repo)?  có: gõ "Hermes: ..." vào terminal Orca
                                                        không: orca agent launch ở worktree chính của repo
              └► Claude đọc kb/ (skill answer-from-kb) hoặc repo, soạn [DRAFT], ghi nguồn
                    SLACK_ORCA_DRAFT=1 (mặc định): bạn gõ duyệt trong chat Orca -> slack_reply.py --send --confirm yes
                    SLACK_ORCA_DRAFT=0: câu trả lời chỉ đọc-và-kiểm-chứng thì session tự gửi; còn lại vẫn chờ duyệt
```

> **Agent cài thay bạn?** Bảo agent: *"Cài slack-orca-bridge theo INSTALL.md trong https://github.com/mankkk208/slack-orca-bridge"*. `INSTALL.md` là runbook từng bước cho agent (chỗ nào phải hỏi bạn đều ghi rõ), `doctor.py` kiểm cài đặt chỉ đọc.

Đã chạy trên Ubuntu 26.04, Hermes v0.22.7, Orca desktop, Claude Code. macOS/Windows chưa thử (đường dẫn Orca CLI khác, xem bước 1).

## Cần có

- Hermes đã cài, gateway chạy bền (`hermes gateway install --start-on-login`) để cron chạy.
- Orca desktop đang mở.
- Claude Code (`claude`) đăng nhập được.
- Token Slack user (`xoxp-…`) **của chính bạn**. Scope: `im:read`, `im:history` (DM), `search:read` (tag), `chat:write` (gửi), `channels:history` / `groups:history` / `mpim:history` (đọc thread). Ở công ty có quy trình cấp token riêng thì lấy theo quy trình đó.

## Cài

```bash
git clone https://github.com/mankkk208/slack-orca-bridge && cd slack-orca-bridge
mkdir -p ~/.hermes/scripts ~/.hermes/slack-orca
cp slack_to_orca.py slack_reply.py ~/.hermes/scripts/
cp config.example.json ~/.hermes/slack-orca/config.json
cp .env.example ~/.hermes/slack-orca/.env && chmod 600 ~/.hermes/slack-orca/.env
orca repo add --path "$PWD"     # session mở ở repo này; tên trong Orca phải trùng home_repo
```

1. **Orca CLI.** Trên Ubuntu `/usr/bin/orca` là trình đọc màn hình GNOME, không phải Orca IDE; cron có PATH tối thiểu nên sẽ gọi nhầm. Đặt `orca_cli` trong `config.json` là đường dẫn tuyệt đối (Linux: `~/.config/orca/linux-orca-cli-shim/orca`; nơi khác: mở terminal trong Orca, chạy `command -v orca`). Kiểm: `orca status` ra `appRunning: true`.
2. **`config.json`.** `my_slack_id` là Slack user id của bạn (Profile → ⋮ → Copy member ID). `allowed` là id → cách bạn gọi người đó; chỉ người trong danh sách này mới mở được session. `home_repo` là `displayName` của repo này trong Orca (`orca repo list --json`, thường là `slack-orca-bridge`). `no_session_root_channels` (tuỳ chọn): channel mà bài tag mở thread không cần session.
3. **`kb/`.** Bỏ vào đó những gì người ta hay hỏi bạn (FAQ, quy trình, hỏi ai việc gì), mỗi chủ đề một file `.md`; xem `kb/README.md` và `kb/example-faq.md`. Session đọc `CLAUDE.md` của repo và dùng skill `answer-from-kb`: chỉ trả lời từ kb, ghi nguồn ngoài draft, kb không có thì nói sẽ kiểm lại và đề xuất nội dung nên thêm. Nội dung `kb/` của bạn đã nằm trong `.gitignore` (trừ hai file mẫu), không bị push; muốn chia sẻ kb cho team thì để `kb/` là một repo private riêng.
4. **`.env`.** Điền `SLACK_USER_TOKEN`. Nếu cron không có sẵn token Claude: `claude setup-token` rồi điền `CLAUDE_CODE_OAUTH_TOKEN`.
5. **Kiểm:** `python3 -I doctor.py` (chỉ đọc, in PASS/WARN/FAIL từng mục, dòng cuối phải là `RESULT OK`). **Thử khô** (không mở chat, không gửi, không lưu state): `SLACK_ORCA_DRY_RUN=1 python3 -I ~/.hermes/scripts/slack_to_orca.py`. Lần chạy thật đầu tiên chỉ ghi mốc, không xử lý tin cũ.
6. **Bật cron:**

```bash
hermes cron create "every 1m" --name slack-orca --script slack_to_orca.py --no-agent --deliver local
hermes cron list
```

Log: `~/.hermes/logs/slack_to_orca.log`.

### Chọn nơi mở session: `SLACK_ORCA_REPO_MODE`

Mỗi lúc chỉ chạy một mode. Giá trị khác ba mode dưới thì script không poll gì và ghi lỗi vào log.

| Mode | Session mở ở | Trả lời từ | Cần thêm |
|---|---|---|---|
| `self` (mặc định) | repo này (`home_repo`) | `kb/` qua skill `answer-from-kb` | điền `kb/` |
| `target` | `target_repo` trong `config.json` (một repo của bạn đã add vào Orca) | code/docs của repo đó | `"target_repo": "<displayName trong Orca>"`; thiếu thì script không poll |
| `multi` | repo do model chọn cho từng tin | code/docs của repo được chọn | `repo_registry.json` (dưới) |

Mode `target` và `multi` mở session ở repo khác, nên không có `CLAUDE.md` và skill `answer-from-kb` của repo này. Muốn session ở đó cũng trả lời từ kb thì copy `.claude/skills/answer-from-kb` và một thư mục `kb/` sang repo đó, rồi thêm một dòng trỏ tới skill trong `CLAUDE.md` của nó.

**Mode `multi`:**

```bash
cp repo_registry.example.json ~/.hermes/slack-orca/repo_registry.json
```

Mỗi repo một mục; `name` phải trùng `displayName` trong `orca repo list --json`; `purpose` viết rõ repo làm gì (model chọn dựa vào đó); `keywords` là dự phòng khi model lỗi; `default` là repo dùng khi không chắc. Mọi repo trong đó phải đã add vào Orca.

## Công tắc

Đặt trong `~/.hermes/slack-orca/.env` hoặc biến môi trường (môi trường thắng). `0`, `false`, `off`, `no` là tắt.

| Biến | Mặc định | Ý nghĩa |
|---|---|---|
| `SLACK_ORCA_DM` | `1` | Poll DM của người trong `allowed` |
| `SLACK_ORCA_REPO_MODE` | `self` | `self`: repo này + `kb/`. `target`: luôn `target_repo`. `multi`: model chọn repo theo `repo_registry.json` |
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

- Luồng DM → chọn repo (nhiều repo) → mở/gõ vào session Orca đã chạy thật hằng ngày từ 16/12/2026 (bản gốc trên máy tác giả).
- Công tắc, nhịp poll, ba mode chọn repo (gồm giá trị sai và `target` thiếu `target_repo`), chốt của `slack_reply.py` đã kiểm bằng dry-run.
- Skill `answer-from-kb` đã thử bằng `claude -p` trong repo này: trả lời đúng từ `kb/example-faq.md`, ghi nguồn, câu kb không có thì nói sẽ kiểm và đề xuất file nên thêm.
- **Chưa kiểm thật:** `slack_reply.py --send` gửi thật, chế độ `SLACK_ORCA_DRAFT=0`, nguồn tag mở session thật, mode `self`/`target` mở session qua Orca thật, cài trên máy sạch, macOS.

## License

MIT
