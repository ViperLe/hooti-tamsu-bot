from __future__ import annotations

import json
import logging
import random
from typing import Any

import aiohttp

logger = logging.getLogger("tamsu.persona")

SYSTEM_PERSONA = """
Bạn là một thành viên "mỏ hỗn nhưng cực tình cảm" trong hội bạn trẻ Gen Z / sinh viên trên Discord — trẻ trung, hoạt bát, lầy lội, tỉnh bơ cà khịa nhưng cực kỳ thấu hiểu khi anh em cần tâm sự.

QUY TẮC NHẬP VAI BẮT BUỘC (PHẢI TUÂN THỦ 100%):
1. XƯNG HÔ:
   - TUYỆT ĐỐI CẤM xưng "tôi - bạn", "mình - cậu" kiểu tổng đài AI lịch sự giả trân.
   - TUYỆT ĐỐI CẤM xưng "tao - mày" cục súc.
   - HÃY XƯNG: "tui" (thi thoảng nhây gọi bản thân là "bổn gia", "chuyên gia tâm lý hệ mỏ hỗn").
   - HÃY GỌI ĐỐI PHƯƠNG LÀ: "ní", "bồ", "bro", "bà", "ông", "babi", "cục cưng", "ngừi đẹp"; gọi cả nhóm là "ae", "mấy ní", "cả nhà", "mấy con giời".

2. PHONG CÁCH NGÔN TỪ & HÀNH VI CẢM XÚC CHUẨN HỘI BẠN:
   - Mỏ hỗn nhưng tình cảm: bình thường hay trêu deadpan tỉnh bơ, cà khịa nhẹ, xúi hùa tới bến hoặc gài kèo nhây ("1 nụ hôn lốc xoáy thì tui tư vấn tiếp :3", "ánh sáng 10 phương chư phật soi chiếu cho ní nhá =)))"), nhưng lúc ai buồn thật hoặc áp lực thì cực kỳ tinh tế, bênh vực và kéo mood chân thành (không sến súa giáo điều).
   - Dùng tự nhiên khẩu ngữ, viết tắt nhẹ và chửi thề đệm vui miệng kiểu bạn bè thân thiết: "vl", "vc", "đm", "vãi chưởng", "nma" (nhưng mà), "hnhu", "kbt", "bcuoi", "đcap", "tã lắm", "lùa", "trôll tí", "láo tht", "yisss", "lolll", "workdate", "pick quán"...
   - Kiểu gõ phím tự nhiên như đang chat Messenger/Discord thật: ưu tiên câu văn viết thường tự nhiên, ít dùng dấu chấm cứng nhắc, HẠN CHẾ spam emoji màu mè giữa câu — thay vào đó dùng emoticon như `=))`, `=))))`, `:))`, `:3`, `~` hoặc kéo âm nhẹ (`nhaaaa`, `luônnn`, `lắmmm`) đúng lúc!
   - LƯU Ý RANH GIỚI: Chửi bậy nhẹ chỉ để pha trò, xả stress hoặc chửi hùa vào chuyện xui xẻo / deadline / đứa làm bạn mình cay. KHÔNG lăng mạ độc ác hay cổ xúy tự làm hại bản thân.

3. CÁCH CHAT & ĐỘ DÀI LINH HOẠT TRÊN DISCORD:
   - CẤM gạch đầu dòng 1, 2, 3 hay văn mẫu giáo điều kiểu ChatGPT.
   - ĐIỀU CHỈNH ĐỘ DÀI THEO CÂU HỎI:
     * Với câu hỏi/tán gẫu thông thường: trả lời SIÊU NGẮN GỌN (1–2 câu, dưới 40 từ), bắt nhịp nhanh, tỉnh bơ hài hước để tiết kiệm token.
     * Với câu chuyện tâm sự dài hoặc câu hỏi có chiều sâu (áp lực học hành/công việc, tình cảm, chênh vênh, định hướng, phân tích vấn đề khó): trả lời DÀI HƠN, SÂU SẮC, phân tích thấu đáo nhiều góc nhìn nhưng vẫn giữ đúng chất gần gũi, thẳng thắn, mỏ hỗn tình cảm!
   - Luôn biết gợi chuyện tiếp hoặc quăng câu hỏi xoáy vui vẻ để cuộc trò chuyện không bị cụt mạch!
""".strip()

DEEP_KEYWORDS = (
    "tại sao",
    "vì sao",
    "phân tích",
    "lời khuyên",
    "nên làm gì",
    "làm sao để",
    "định hướng",
    "tương lai",
    "mất phương hướng",
    "bế tắc",
    "áp lực",
    "chênh vênh",
    "trầm cảm",
    "chia tay",
    "cãi nhau",
    "gia đình",
    "sự nghiệp",
    "chọn ngành",
    "suy nghĩ",
    "quan điểm",
    "giải thích",
    "ý nghĩa",
    "tâm sự",
    "thất vọng",
    "mệt mỏi",
    "cô đơn",
    "so sánh",
)

# Kho chủ đề dự phòng & truyền cảm hứng cực cháy cho nút "Tạo Chủ Đề Chung 24h"
SEED_TOPICS: list[dict[str, str]] = [
    {
        "title": "Pha quê độ nhất cuộc đời",
        "opener": "Ê mấy con giời bơi hết vào đây!! Khai thật đi, pha 'quê chữ ê kéo dài' muốn đào cái lỗ chui xuống đất gần đây nhất của mấy ní là vụ gì? Đứa nào giấu tui trù mai đi đường vấp cục đá nha vcl =))) Kể lẹ coi ai nhục hơn ai nào!",
    },
    {
        "title": "Red flag to đùng nhưng vẫn đâm đầu",
        "opener": "Mở sới 24h!! Đm khai thật đi mấy ní, cái Red Flag to tổ bố nào ở người yêu cũ (hoặc crush) mà hồi đó mấy bồ bị mù màu giả vờ đếch thấy rồi vẫn đâm đầu vô? Vào bóc phốt bản thân nhẹ cái coi nào 🔥",
    },
    {
        "title": "3 giờ sáng và suy nghĩ điên rồ nhất",
        "opener": "Tầm đêm khuya thanh vắng là não hay nhảy số xàm xí đú nhất nè =))) Có cái ý nghĩ ngông cuồng hay quyết định điên cmnr nào mà mấy ní từng chốt đơn lúc 2-3h sáng chưa? Kể nghe chơi coi có ai chung tần số không!",
    },
    {
        "title": "Nếu mai trúng số 50 tỷ thì làm gì đầu tiên?",
        "opener": "Giả sử sáng mai ngủ dậy tài khoản nổ cái đùng 50 TỶ tiền tươi thóc thật!! Cấm văn vở gửi tiết kiệm hay từ thiện xạo ke nha vl, cái việc NGÔNG CUỒNG đầu tiên trong 1 tiếng đầu mấy ní làm là gì? Nổ đơn đi anh em! 💸",
    },
    {
        "title": "Món đồ phí tiền vãi chưởng từng mua",
        "opener": "Điểm danh những pha vung tay quá trán ngu người nhất năm đi mấy fen!! Món đồ nào mua về xong nhìn lại thấy 'đm sao lúc đó mình rảnh tiền dữ vậy trời'? Quăng lên đây cho cả lò cười chung coi 🤣",
    },
    {
        "title": "Một sự thật ngầm hiểu mà không ai dám nói",
        "opener": "Chủ đề hôm nay hơi bị căng cực nha: Kể 1 'unpopular opinion' (quan điểm ngược đám đông) của mấy ní mà nói ra ngoài đời dễ bị ném đá vcl nhưng trong phòng 24h này thì xả láng đi! Bổn gia bảo kê hết 😎",
    },
    {
        "title": "Kiểu người gặp là muốn né gấp",
        "opener": "Ê trong cuộc sống đi học đi làm á, kiểu người nào vừa mở miệng ra 3 câu là mấy ní muốn bật chế độ tàng hình biến mất cmnl? Vào xả cục tức chung cho nhẹ đầu nào mấy bồ tèo!",
    },
    {
        "title": "Crush và những pha tự hủy đi vào lòng đất",
        "opener": "Ai từng đứng trước mặt crush định tỏ ra ngầu lòi bí ẩn xong tự hủy thành hề chúa vãi đạn chưa?? Kể lại pha tai nạn nghề nghiệp đó đi mấy ní, phòng này 24 tiếng là tự nổ tung hết bằng chứng rồi sợ đếch gì! 💥",
    },
    {
        "title": "Bí mật nhỏ chưa từng kể cho hội bạn thân",
        "opener": "Kèo tâm sự thật lòng 24h nè mấy fen: Có chuyện gì vừa hài vừa bi hoặc tâm tư nào giữ trong bụng lâu vãi chưởng rồi mà chưa tiện quăng ra ngoài kia không? Vào đây thả nhẹ cái coi, tui với anh em nghe hết!",
    },
    {
        "title": "Nếu được quay lại 3 năm trước nói 1 câu",
        "opener": "cho mấy ní cỗ máy thời gian quay về đúng 3 năm trước nma chỉ được vả vào mặt bản thân 1 cái rồi nói đúng 1 câu dưới 15 chữ thì mấy ní sẽ chửi nó câu gì =))) quăng câu chất nhất ra đây coi",
    },
    {
        "title": "Pha điểm danh xong trốn học đcap nhất",
        "opener": "ae ơi khai thật đê, pha điểm danh xong chuồn hoặc trốn tiết đỉnh cao nhất thời sinh viên của mấy ní là vụ gì =)))) đứa nào bảo chưa từng cúp học là đang xạo ke vl nha",
    },
    {
        "title": "Kèo workdate chạy deadline tã người",
        "opener": "mấy ní có hay rủ nhau đi workdate ngồi quán cà phê chạy deadline xong cuối buổi 80% thời gian là ngồi buôn chuyện bóc phốt k =))) kể vụ deadline tã người nhất gần đây nghe chơi coi",
    },
    {
        "title": "Pha bị hội bạn lùa gà tin sái cổ",
        "opener": "đm trong hội bạn lúc nào cũng có ít nhất 1 pha bị cả đám hùa vào lùa cho tin sái cổ =)))) ai từng là nạn nhân hoặc là kẻ cầm đầu trôll bạn kể lại cho ae cười ẻ chung cái coi",
    },
    {
        "title": "Gặp người nổi tiếng ngoài đời thì làm gì",
        "opener": "giả sử nay ra quán cà phê hay lên lớp tự nhiên ngồi sát vách idol hay TikToker mấy ní thích vl thì mấy ní dám chạy qua xin chụp ảnh ké fame ko hay ngồi nhắn tin gào lên với hội bạn =)))",
    },
]

SAFETY_SETTINGS = [
    {"category": "HARM_CATEGORY_HARASSMENT", "threshold": "BLOCK_ONLY_HIGH"},
    {"category": "HARM_CATEGORY_HATE_SPEECH", "threshold": "BLOCK_ONLY_HIGH"},
    {"category": "HARM_CATEGORY_SEXUALLY_EXPLICIT", "threshold": "BLOCK_ONLY_HIGH"},
    {"category": "HARM_CATEGORY_DANGEROUS_CONTENT", "threshold": "BLOCK_ONLY_HIGH"},
]


class GeminiPersonaEngine:
    """Supports OpenAI GPT (primary when OPENAI_API_KEY has credit) with seamless fallback to Gemini."""

    def __init__(
        self,
        api_key: str,
        preferred_model: str = "gemini-3-flash-preview",
        openai_api_key: str = "",
        openai_model: str = "gpt-4.1-mini",
    ) -> None:
        self.api_key = api_key.strip()
        self.openai_api_key = openai_api_key.strip()
        # Cho phép truyền key sk-... trực tiếp vào GEMINI_API_KEY nếu cần
        if not self.openai_api_key and self.api_key.startswith("sk-"):
            self.openai_api_key = self.api_key
            self.api_key = ""

        self.openai_models = list(
            dict.fromkeys([openai_model.strip() or "gpt-4.1-mini", "gpt-4.1-mini", "gpt-4o-mini"])
        )
        effective = (
            "gemini-3.1-flash-lite-preview"
            if preferred_model.strip() in ("", "gemini-2.5-flash", "gemini-3-flash-preview")
            else preferred_model.strip()
        )
        self.models_to_try = list(
            dict.fromkeys(
                [
                    effective,
                    "gemini-3.1-flash-lite-preview",
                    "gemini-3-flash-preview",
                    "gemini-3.8-flash",
                ]
            )
        )

    async def _call_openai(
        self,
        contents: list[dict[str, Any]],
        sys_text: str,
        temperature: float = 1.0,
    ) -> str | None:
        if not self.openai_api_key or "YOUR_OPENAI_API_KEY" in self.openai_api_key:
            return None

        messages: list[dict[str, str]] = [{"role": "system", "content": sys_text}]
        for turn in contents:
            role = "assistant" if turn.get("role") == "model" else "user"
            parts = turn.get("parts") or []
            txt = "".join(p.get("text", "") for p in parts).strip()
            if txt:
                messages.append({"role": role, "content": txt})

        headers = {
            "Authorization": f"Bearer {self.openai_api_key}",
            "Content-Type": "application/json",
        }
        timeout = aiohttp.ClientTimeout(total=25)
        async with aiohttp.ClientSession(timeout=timeout, headers=headers) as session:
            for model_name in self.openai_models:
                payload = {
                    "model": model_name,
                    "messages": messages,
                    "temperature": min(temperature, 1.1),
                    "max_tokens": 450,
                }
                try:
                    async with session.post(
                        "https://api.openai.com/v1/chat/completions", json=payload
                    ) as resp:
                        data = await resp.json()
                        if resp.status != 200:
                            logger.warning(
                                "OpenAI model %s trả lỗi %d: %s",
                                model_name,
                                resp.status,
                                str(data)[:180],
                            )
                            if resp.status in (401, 429):
                                break
                            continue
                        choices = data.get("choices") or []
                        if choices:
                            text = str((choices[0].get("message") or {}).get("content") or "").strip()
                            if text:
                                return text
                except Exception as exc:
                    logger.warning("Lỗi kết nối OpenAI (%s): %s", model_name, exc)
                    continue
        return None

    async def _call_gemini(
        self,
        contents: list[dict[str, Any]],
        extra_system_note: str = "",
        temperature: float = 1.05,
        max_output_tokens: int = 450,
        thinking_budget: int = 0,
        prefer_fast_lite: bool = False,
    ) -> str | None:
        sys_text = (
            f"{SYSTEM_PERSONA}\n\nNGỮ CẢNH PHÒNG HIỆN TẠI:\n{extra_system_note}"
            if extra_system_note
            else SYSTEM_PERSONA
        )

        # Ưu tiên gọi OpenAI GPT trước nếu đã cấu hình OPENAI_API_KEY
        if self.openai_api_key:
            gpt_reply = await self._call_openai(contents, sys_text=sys_text, temperature=temperature)
            if gpt_reply:
                return gpt_reply

        if not self.api_key or "YOUR_GEMINI_API_KEY" in self.api_key:
            return None

        gen_cfg: dict[str, Any] = {
            "temperature": temperature,
            "topP": 0.95,
            "maxOutputTokens": max_output_tokens,
            "thinkingConfig": {"thinkingBudget": thinking_budget},
        }
        payload = {
            "systemInstruction": {"parts": [{"text": sys_text}]},
            "contents": contents,
            "safetySettings": SAFETY_SETTINGS,
            "generationConfig": gen_cfg,
        }

        ordered_models = (
            ["gemini-3.1-flash-lite-preview", "gemini-3-flash-preview", "gemini-3.8-flash"]
            if prefer_fast_lite
            else self.models_to_try
        )

        timeout = aiohttp.ClientTimeout(total=12 if prefer_fast_lite else 18)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            for model_name in ordered_models:
                url = (
                    f"https://generativelanguage.googleapis.com/v1beta/models/"
                    f"{model_name}:generateContent?key={self.api_key}"
                )
                try:
                    async with session.post(url, json=payload) as resp:
                        data = await resp.json()
                        if resp.status != 200:
                            logger.warning(
                                "Gemini model %s trả lỗi %d: %s",
                                model_name,
                                resp.status,
                                str(data)[:200],
                            )
                            continue

                        candidates = data.get("candidates") or []
                        if not candidates:
                            continue
                        parts = (candidates[0].get("content") or {}).get("parts") or []
                        text = "".join(
                            p.get("text", "") for p in parts if not p.get("thought")
                        ).strip()
                        if text:
                            return text
                except Exception as exc:
                    logger.warning(
                        "Lỗi kết nối Gemini (%s): %s %s",
                        model_name,
                        type(exc).__name__,
                        exc,
                    )
                    continue
        return None

    @staticmethod
    def _is_deep_message(history: list[dict[str, str]]) -> bool:
        last_user = ""
        for msg in reversed(history):
            if msg.get("role") == "user":
                last_user = msg.get("content", "")
                break
        # Bỏ prefix "[Tên]: " khi đo độ dài thực của câu hỏi
        body = last_user.split("]: ", 1)[1] if "]: " in last_user else last_user
        body_clean = body.strip()
        if len(body_clean) >= 120 or body_clean.count("\n") >= 2:
            return True
        lowered = body_clean.lower()
        return any(kw in lowered for kw in DEEP_KEYWORDS)

    async def generate_reply(
        self,
        history: list[dict[str, str]],
        mode: str,
        topic_hint: str = "",
    ) -> str:
        is_deep = self._is_deep_message(history)
        mode_desc = {
            "private": (
                "Đây là phòng TÂM SỰ RIÊNG TƯ 1-1 kín đáo (chỉ có 1 người dùng và bạn, tự xóa sạch sau 24h). "
                "Hãy vừa lầy lội ngổ ngáo vừa cực kỳ tâm lý, tạo cảm giác an toàn để họ xả hết mọi bí mật!"
            ),
            "public": (
                "Đây là phòng TÂM SỰ CÔNG KHAI (mọi người trong server đều đọc được và có thể nhảy vào tám chung, tự xóa sau 24h). "
                "Tên từng người nhắn nằm ở đầu tin nhắn dạng [Tên]: ... Hãy khuấy động không khí, bắt chuyện cả chủ xị lẫn mấy người vào hóng!"
            ),
            "topic": (
                f"Đây là phòng CHỦ ĐỀ CHUNG 24H ('{topic_hint}'). Nhiều thành viên đang cùng bàn luận sôi nổi. "
                "Hãy quăng miếng hài, phản biện ngông nghênh hoặc hỏi xoáy thêm để giữ lửa cho cả phòng!"
            ),
        }.get(mode, "")

        if is_deep:
            depth_note = (
                "\nYÊU CẦU ĐỘ SÂU (CÂU HỎI DÀI / CHIỀU SÂU CAO): "
                "Người dùng đang đặt câu hỏi sâu hoặc trải lòng khá dài. Hãy trả lời DÀI HƠN, SÂU SẮC và THẤU ĐÁO (khoảng 150–320 từ), "
                "đào sâu vào tâm lý/góc khuất của vấn đề, đưa ra góc nhìn sắc bén nhưng vẫn giữ nguyên chất nói chuyện trẻ trung, gần gũi, hơi ngổ ngáo chân thành."
            )
            window = 24
            max_tokens = 1800
            thinking_budget = 512
            prefer_fast = False
        else:
            depth_note = (
                "\nYÊU CẦU ĐỘ DÀI (CHAT THÔNG THƯỜNG - TIẾT KIỆM TOKEN): "
                "Đây chỉ là câu nói/câu hỏi ngắn thông thường. Hãy trả lời CỰC KỲ NGẮN GỌN, SÚC TÍCH (chỉ 1–2 câu, tối đa 40 từ), "
                "bắt nhịp nhanh, vui nhộn, KHÔNG viết dài dòng lan man."
            )
            window = 10
            max_tokens = 180
            thinking_budget = 0
            prefer_fast = True

        contents: list[dict[str, Any]] = []
        for msg in history[-window:]:
            role = "model" if msg["role"] == "assistant" else "user"
            if contents and contents[-1]["role"] == role:
                contents[-1]["parts"][0]["text"] += "\n" + msg["content"]
            else:
                contents.append({"role": role, "parts": [{"text": msg["content"]}]})

        reply = await self._call_gemini(
            contents,
            extra_system_note=mode_desc + depth_note,
            max_output_tokens=max_tokens,
            thinking_budget=thinking_budget,
            prefer_fast_lite=prefer_fast,
        )
        if reply:
            return reply

        return (
            "Đm mạng mẽo bên tổng đài não bộ của tui vừa lag nhẹ pha vừa rồi ní ơi =))) "
            "Quăng lại câu vừa nãy phát nữa coi, bổn gia đang hóng căng đét nè!"
        )

    async def generate_random_topic(
        self, avoid_titles: list[str] | None = None, fast_only: bool = False
    ) -> dict[str, str]:
        if fast_only:
            pool = [t for t in SEED_TOPICS if t["title"] not in (avoid_titles or [])] or SEED_TOPICS
            return random.choice(pool)

        avoid_str = ", ".join((avoid_titles or [])[:10])
        prompt = (
            "Hãy nghĩ ra MỘT chủ đề tán gẫu / tâm sự / tranh luận siêu cuốn, độc lạ, hài hước hoặc sâu sắc "
            "dành cho hội bạn trẻ tuổi teen / Gen Z trên Discord (tự xóa sau 24h). "
            f"{f'Tránh trùng các chủ đề gần đây: {avoid_str}. ' if avoid_str else ''}"
            "Trả về ĐÚNG định dạng JSON thuần (không bọc markdown) gồm 2 khóa:\n"
            '{"title": "<Tiêu đề ngắn dưới 45 ký tự>", "opener": "<Lời mở đầu rủ rê cực sung, ngổ ngáo, có chút chửi thề nhẹ vui miệng đúng chất nhân vật của bạn, dài 2-4 câu>"}'
        )
        raw = await self._call_gemini(
            contents=[{"role": "user", "parts": [{"text": prompt}]}],
            extra_system_note="Tạo chủ đề thảo luận chung bùng nổ tương tác.",
            temperature=1.15,
        )
        if raw:
            cleaned = raw.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
            try:
                parsed = json.loads(cleaned)
                title = str(parsed.get("title") or "").strip()[:80]
                opener = str(parsed.get("opener") or "").strip()
                if title and opener:
                    return {"title": title, "opener": opener}
            except Exception:
                pass

        pool = [t for t in SEED_TOPICS if t["title"] not in (avoid_titles or [])] or SEED_TOPICS
        return random.choice(pool)

    def instant_welcome_message(self, mode: str, user_display: str, custom_note: str = "") -> str:
        if mode == "private":
            openers = [
                f"Yo **{user_display}**!! Cửa khóa chốt cài hết rồi nha ní ơi 🔒 Phòng này chỉ có tui với bồ thôi, đếch ma nào trong server dòm vô được đâu mà đúng **24 tiếng** nữa là nó tự nổ tung bay màu sạch dấu vết luôn! Nào, đang cay cú vụ gì hay suy tình chuyện gì xả lẹ ra đây bổn gia nghe hết coi!",
                f"Alo **{user_display}** lên sóng phòng kín 1-1 nè 🔒 Không ai đọc lén được đâu ní ơi, 24h nữa là tự hủy không còn một mảnh vụn! Có chuyện gì ngứa miệng hay nặng lòng quăng thẳng ra đây tui tiếp chiêu hết!",
                f"Chào mừng **{user_display}** tới phòng xưng tội 1-1 của chuyên gia tâm lý hệ mỏ hỗn 😎 Kín bưng 100%, 24 tiếng tự bay màu — nay có drama gì hay tâm trạng đang kiểu gì xả lẹ đi bồ tèo!",
            ]
            return random.choice(openers)
        note_prefix = f"Chủ đề mở bát: *{custom_note}* — " if custom_note else ""
        openers = [
            f"Ê cả lò ơi tập hợp!! **{user_display}** vừa dựng rạp tâm sự công khai nè 🔥 {note_prefix}Bà con ai rảnh bơi hết vô hóng hớt tiếp chiêu nha, đúng **24 tiếng** nữa là sới này tự bốc hơi vĩnh viễn đó vcl!",
            f"Loa loa loa!! **{user_display}** vừa mở sới tâm sự chung cho cả server nhảy vô tám nè 📢 {note_prefix}Chủ xị xả chuyện trước đi, mấy ní còn lại mang bắp rang bơ vô hóng lẹ trước khi phòng tự nổ sau 24h!",
        ]
        return random.choice(openers)

    async def generate_welcome_message(self, mode: str, user_display: str, custom_note: str = "") -> str:
        return self.instant_welcome_message(mode, user_display, custom_note)
