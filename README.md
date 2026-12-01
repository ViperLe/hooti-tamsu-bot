# 🔥 Hooti Tâm Sự Bot (24h Self-Destruct & Teen Rebel Persona)

Bot Discord chuyên trị tâm sự, cà khịa và đốt chủ đề chung cho hội bạn **Hooti Fruitti**:
- **Kênh sảnh khóa chat (`#goc-tam-su`)**: Thành viên bình thường **không thể gõ tin nhắn ở sảnh**, chỉ có quyền bấm nút chức năng trên bảng điều khiển của Bot.
- **3 chế độ mở cuộc trò chuyện**:
  1. 🔒 **Tâm Sự Cá Nhân (Kín 1-1)**: Tạo luồng riêng tư (`Private Thread`) chỉ người bấm và Bot nhìn thấy.
  2. 📢 **Tâm Sự Cùng Mọi Người**: Tạo luồng mở (`Public Thread`) để cả server đọc được và vào tâm sự chung cùng bạn & Bot.
  3. 🎲 **Tạo Chủ Đề Chung (Random 24h)**: Bot tự nảy số nghĩ ra một chủ đề bất kỳ siêu cuốn / siêu bựa cho cả hội nhảy vào bàn tán.
- **Cá tính ngổ ngáo, trẻ trung (Teen / Gen Z)**: Xưng `tui - ní/bồ/fen/mấy con giời` (không văn mẫu AI, không xưng `tao - mày`), hoạt bát, lầy lội, chêm chút chửi thề nhẹ vui miệng đúng chất bạn bè đồng trang lứa, kèm nút gợi ý đổi chủ đề bất cứ lúc nào.
- **Tự hủy 100% sau đúng 24 giờ**: Mọi luồng chat được tạo đều tự động cảnh báo khi còn 15 phút và **tự xóa vĩnh viễn trên Discord + xóa sạch lịch sử SQLite** sau đúng 24 giờ kể từ lúc bắt đầu.

---

## 🚀 Cách lấy 2 mã kết nối miễn phí (2 phút)

### 1. Tạo Bot Discord & lấy `DISCORD_BOT_TOKEN`
1. Mở [Discord Developer Portal](https://discord.com/developers/applications) ➔ bấm **New Application** ➔ đặt tên (ví dụ: `Chiến Thần Tâm Sự`).
2. Vào mục **Bot** ở cột trái:
   - Bấm **Reset Token** ➔ copy mã lưu vào `DISCORD_BOT_TOKEN`.
   - Kéo xuống phần **Privileged Gateway Intents** ➔ **BẬT công tắc `MESSAGE CONTENT INTENT`** *(bắt buộc để Bot đọc được tin nhắn tâm sự)* ➔ bấm **Save Changes**.
3. Vào mục **OAuth2** ➔ tích chọn `bot` và `applications.commands` ở ô Scopes ➔ ở bảng Bot Permissions bên dưới tích chọn:
   - `Manage Channels`, `Manage Threads`, `Create Public Threads`, `Create Private Threads`, `Send Messages`, `Send Messages in Threads`, `Manage Messages`, `Embed Links`, `Read Message History`.
4. Copy đường link **Generated URL** ở cuối trang, mở trên trình duyệt và chọn thêm vào server **Hooti Fruitti**!

### 2. Lấy `GEMINI_API_KEY` miễn phí
1. Mở [Google AI Studio](https://aistudio.google.com/apikey) (đăng nhập bằng Gmail của bạn).
2. Bấm **Create API key** ➔ copy mã bắt đầu bằng `AIza...` lưu vào `GEMINI_API_KEY`.

---

## ▶️ Chạy Bot
```bash
cd ~/.gemini/antigravity/scratch/hooti-tamsu-bot
cp .env.example .env
# Dán DISCORD_BOT_TOKEN và GEMINI_API_KEY vào file .env, sau đó chạy:
.venv/bin/python3 -m src.bot
```

Ngay khi Bot vừa online trong **Hooti Fruitti**, nó sẽ **tự động tạo kênh `#goc-tam-su`**, khóa quyền nhắn tin của người thường và ghim sẵn bảng 3 nút chức năng! (Hoặc Admin có thể gõ `/setup_tamsu` bất kỳ lúc nào để đổi sang tên kênh khác).
