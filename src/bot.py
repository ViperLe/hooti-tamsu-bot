from __future__ import annotations

import argparse
import asyncio
import logging
import os
import pathlib
import sys
import time
import warnings
from typing import Optional

warnings.filterwarnings("ignore", message=".*urllib3 v2 only supports OpenSSL.*")

import discord
from discord import app_commands
from discord.ext import commands, tasks
from dotenv import load_dotenv

from .persona import GeminiPersonaEngine
from .storage import SessionStore

ROOT_DIR = pathlib.Path(__file__).resolve().parent.parent
DB_PATH = ROOT_DIR / "data" / "sessions.sqlite3"

logger = logging.getLogger("tamsu.bot")


def build_lobby_embed() -> discord.Embed:
    embed = discord.Embed(
        title="🔥 TRẠM TÂM SỰ & ĐỐT CHỦ ĐỀ 24H 🔥",
        description=(
            "Ê mấy ní! Kênh sảnh này **khóa mõm không cho chat trực tiếp** đâu nha — "
            "muốn xả nỗi lòng, bóc chuyện đời hay rủ cả hội chém gió thì **chọn một nút bên dưới**!\n\n"
            "🔒 **Tâm Sự Cá Nhân (Kín 1-1)**\n"
            "> Mở phòng bí mật chỉ có **mình bồ + Chiến Thần Bot**. Không một ai khác trong server thấy hay đọc được!\n\n"
            "📢 **Tâm Sự Cùng Mọi Người**\n"
            "> Dựng sới tâm sự công khai để **tất cả anh em trong server** đều đọc được và nhảy vào hóng, chia sẻ, chửi hùa cùng bồ & Bot!\n\n"
            "🎲 **Tạo Chủ Đề Chung (Random 24h)**\n"
            "> Đang rảnh đếch biết nói gì? Bấm phát để Bot tự nảy số quăng ra **1 chủ đề cực cuốn / cực bựa** cho cả lò vào bàn tán!\n\n"
            "⏳ **Lưu ý vàng:** Mọi cuộc trò chuyện ở đây chỉ sống đúng **24 GIỜ** kể từ lúc bấm tạo — hết 24h là **tự động nổ tung xóa sạch 100% dấu vết**!"
        ),
        color=0xFF477E,
    )
    embed.set_footer(text="Hooti Fruitti • Xả láng đi vì 24h sau mọi thứ sẽ bay màu 💣")
    return embed


class PublicConfessModal(discord.ui.Modal, title="📢 Mở Sới Tâm Sự Cùng Mọi Người"):
    topic_input = discord.ui.TextInput(
        label="Đặt tên sới hoặc nhá hàng câu chuyện (tuỳ chọn)",
        placeholder="VD: Vừa cãi nhau với bồ cay vãi chưởng / Chuyện đi học hôm nay...",
        required=False,
        max_length=80,
    )

    def __init__(self, bot: "TamSuBot") -> None:
        super().__init__()
        self.bot = bot

    async def on_submit(self, interaction: discord.Interaction) -> None:
        custom_note = str(self.topic_input.value or "").strip()
        await self.bot.start_confession_thread(
            interaction=interaction,
            mode="public",
            custom_note=custom_note,
        )


class ThreadActionView(discord.ui.View):
    """Buttons placed inside each active 24h thread for topic suggestions or early deletion."""

    def __init__(self, bot: "TamSuBot") -> None:
        super().__init__(timeout=None)
        self.bot = bot

    @discord.ui.button(
        label="Gợi Ý / Đổi Chủ Đề Khác",
        emoji="🎲",
        style=discord.ButtonStyle.secondary,
        custom_id="tamsu:thread_reroll",
    )
    async def reroll_topic(
        self, interaction: discord.Interaction, _: discord.ui.Button
    ) -> None:
        if not isinstance(interaction.channel, discord.Thread):
            await interaction.response.send_message(
                "Nút này chỉ xài trong luồng tâm sự thôi ní ơi!", ephemeral=True
            )
            return

        sess = await self.bot.ensure_thread_session_loaded(interaction.channel)
        if not sess:
            await interaction.response.send_message(
                "Phòng này không thuộc quản lý của Trạm Tâm Sự rồi!", ephemeral=True
            )
            return

        await interaction.response.defer()
        avoid = self.bot.store.recent_topic_titles(interaction.guild_id or 0)
        topic = await self.bot.ai.generate_random_topic(avoid_titles=avoid)
        msg_text = (
            f"🎲 **ĐỔI GIÓ CHỦ ĐỀ MỚI NÈ MẤY NÍ: {topic['title'].upper()}**\n\n"
            f"{topic['opener']}"
        )
        self.bot.store.add_message(interaction.channel.id, "assistant", msg_text)
        await interaction.followup.send(msg_text)

    @discord.ui.button(
        label="Xóa Phòng Ngay",
        emoji="💣",
        style=discord.ButtonStyle.danger,
        custom_id="tamsu:thread_nuke",
    )
    async def nuke_now(
        self, interaction: discord.Interaction, _: discord.ui.Button
    ) -> None:
        if not isinstance(interaction.channel, discord.Thread):
            return

        sess = await self.bot.ensure_thread_session_loaded(interaction.channel)
        is_admin = (
            isinstance(interaction.user, discord.Member)
            and interaction.user.guild_permissions.manage_threads
        )
        owner_id = int(sess["owner_id"]) if sess else 0
        if owner_id and interaction.user.id != owner_id and not is_admin:
            await interaction.response.send_message(
                "Ê bậy nha! Chỉ chủ xị mở phòng này (hoặc Admin) mới được bấm nút tự hủy sớm thôi ní ơi 😎",
                ephemeral=True,
            )
            return

        await interaction.response.send_message(
            "💣 Chốt đơn hủy phòng! Tự nổ tung sau 3 giây... Bái bai mấy ní!",
        )
        await asyncio.sleep(3)
        await self.bot.destroy_thread_session(interaction.channel.id, sess)


class LobbyPanelView(discord.ui.View):
    """Persistent main buttons in the locked lobby channel."""

    def __init__(self, bot: "TamSuBot") -> None:
        super().__init__(timeout=None)
        self.bot = bot

    @discord.ui.button(
        label="Tâm Sự Cá Nhân (Kín 1-1)",
        emoji="🔒",
        style=discord.ButtonStyle.primary,
        custom_id="tamsu:btn_private",
    )
    async def create_private(
        self, interaction: discord.Interaction, _: discord.ui.Button
    ) -> None:
        await self.bot.start_confession_thread(interaction=interaction, mode="private")

    @discord.ui.button(
        label="Tâm Sự Cùng Mọi Người",
        emoji="📢",
        style=discord.ButtonStyle.success,
        custom_id="tamsu:btn_public",
    )
    async def create_public(
        self, interaction: discord.Interaction, _: discord.ui.Button
    ) -> None:
        await interaction.response.send_modal(PublicConfessModal(self.bot))

    @discord.ui.button(
        label="Tạo Chủ Đề Chung (Random 24h)",
        emoji="🎲",
        style=discord.ButtonStyle.secondary,
        custom_id="tamsu:btn_topic",
    )
    async def create_random_topic(
        self, interaction: discord.Interaction, _: discord.ui.Button
    ) -> None:
        await self.bot.start_random_topic_thread(interaction=interaction)


class TamSuBot(commands.Bot):
    def __init__(
        self,
        store: SessionStore,
        ai: GeminiPersonaEngine,
        ttl_hours: float = 24.0,
        default_lobby_name: str = "goc-tam-su",
        max_run_minutes: Optional[int] = None,
    ) -> None:
        intents = discord.Intents.default()
        intents.guilds = True
        intents.messages = True
        intents.message_content = True

        super().__init__(command_prefix="!", intents=intents)
        self.store = store
        self.ai = ai
        self.ttl_seconds = int(ttl_hours * 3600)
        self.default_lobby_name = default_lobby_name
        self.max_run_minutes = max_run_minutes
        self._thread_locks: dict[int, asyncio.Lock] = {}
        self._pending_tasks: dict[int, asyncio.Task[None]] = {}

    async def setup_hook(self) -> None:
        self.add_view(LobbyPanelView(self))
        self.add_view(ThreadActionView(self))
        self.cleanup_loop.start()
        if self.max_run_minutes and self.max_run_minutes > 0:
            asyncio.create_task(self._auto_shutdown_timer(self.max_run_minutes))
        await self.tree.sync()

    async def _auto_shutdown_timer(self, minutes: int) -> None:
        await asyncio.sleep(minutes * 60)
        logger.info("Đã chạy đủ %d phút trên GitHub Actions, đóng phiên sạch sẽ để chuyển ca...", minutes)
        await self.close()

    async def on_ready(self) -> None:
        logger.info("Đã đăng nhập Discord: %s (ID: %s)", self.user, self.user.id if self.user else "?")
        for guild in self.guilds:
            try:
                lobby_ch = await self.ensure_lobby_channel(guild, self.default_lobby_name)
                await self.recover_existing_threads(guild, lobby_ch)
                self.tree.copy_global_to(guild=guild)
                await self.tree.sync(guild=guild)
            except Exception as exc:
                logger.warning("Lỗi đồng bộ sảnh tại server %s: %s", guild.name, exc)

    async def on_guild_join(self, guild: discord.Guild) -> None:
        logger.info("Vừa được mời vào server mới: %s — tự động dựng kênh sảnh!", guild.name)
        try:
            await self.ensure_lobby_channel(guild, self.default_lobby_name)
            self.tree.copy_global_to(guild=guild)
            await self.tree.sync(guild=guild)
        except Exception as exc:
            logger.warning("Lỗi khởi tạo sảnh khi vào server %s: %s", guild.name, exc)

    async def recover_existing_threads(
        self, guild: discord.Guild, lobby_ch: discord.TextChannel
    ) -> None:
        """Stateless recovery for GitHub Actions restarts using Discord's native thread.created_at."""
        active_threads = await guild.active_threads()
        recovered = 0
        for th in active_threads:
            if th.parent_id != lobby_ch.id:
                continue
            if self.store.get_session(th.id):
                continue

            created_ts = int(th.created_at.timestamp()) if th.created_at else int(time.time())
            expires_ts = created_ts + self.ttl_seconds
            mode = (
                "private"
                if th.type == discord.ChannelType.private_thread or th.name.startswith("🔒")
                else ("topic" if th.name.startswith("🎲") else "public")
            )
            with self.store._connect() as conn:
                conn.execute(
                    """
                    INSERT OR IGNORE INTO sessions
                    (thread_id, guild_id, lobby_channel_id, lobby_invite_msg_id, owner_id, mode, topic_title, created_at, expires_at, warned)
                    VALUES (?, ?, ?, NULL, ?, ?, ?, ?, ?, 0)
                    """,
                    (
                        th.id,
                        guild.id,
                        lobby_ch.id,
                        th.owner_id or 0,
                        mode,
                        th.name,
                        created_ts,
                        expires_ts,
                    ),
                )
            recovered += 1
        if recovered:
            logger.info("Đã khôi phục theo dõi 24h cho %d luồng đang mở trên %s", recovered, guild.name)

    async def ensure_thread_session_loaded(
        self, thread: discord.Thread
    ) -> Optional[dict[str, object]]:
        sess = self.store.get_session(thread.id)
        if sess:
            return sess
        if thread.parent_id and self.store.is_lobby_channel(thread.parent_id) and thread.guild:
            lobby_ch = thread.guild.get_channel(thread.parent_id)
            if isinstance(lobby_ch, discord.TextChannel):
                await self.recover_existing_threads(thread.guild, lobby_ch)
                return self.store.get_session(thread.id)
        return None

    async def hydrate_history_if_empty(self, thread: discord.Thread) -> list[dict[str, str]]:
        history = self.store.get_history(thread.id, limit=24)
        if history:
            return history
        try:
            msgs = [m async for m in thread.history(limit=20, oldest_first=True)]
            for m in msgs:
                txt = m.clean_content.strip()
                if not txt:
                    continue
                if self.user and m.author.id == self.user.id:
                    # Bỏ phần tiêu đề hệ thống ở tin nhắn chào đầu tiên nếu có
                    if "────────────────────────\n" in txt:
                        txt = txt.split("────────────────────────\n", 1)[1]
                    self.store.add_message(thread.id, "assistant", txt)
                elif not m.author.bot:
                    self.store.add_message(thread.id, "user", f"[{m.author.display_name}]: {txt}")
        except Exception as exc:
            logger.debug("Không đọc được lịch sử cũ của thread %s: %s", thread.id, exc)
        return self.store.get_history(thread.id, limit=24)

    async def ensure_lobby_channel(
        self, guild: discord.Guild, channel_name: str
    ) -> discord.TextChannel:
        overwrites: dict[discord.Role | discord.Member, discord.PermissionOverwrite] = {
            guild.default_role: discord.PermissionOverwrite(
                view_channel=True,
                read_message_history=True,
                send_messages=False,
                create_public_threads=False,
                create_private_threads=False,
                add_reactions=False,
                send_messages_in_threads=True,
            ),
        }
        if guild.me:
            gp = guild.me.guild_permissions
            bot_ow = discord.PermissionOverwrite(
                view_channel=True,
                send_messages=True,
                send_messages_in_threads=True,
                create_public_threads=True,
                create_private_threads=True,
                read_message_history=True,
                embed_links=True,
            )
            if gp.manage_channels:
                bot_ow.manage_channels = True
            if gp.manage_threads:
                bot_ow.manage_threads = True
            if gp.manage_messages:
                bot_ow.manage_messages = True
            overwrites[guild.me] = bot_ow

        channel = discord.utils.get(guild.text_channels, name=channel_name)
        if channel is None:
            channel = await guild.create_text_channel(
                name=channel_name,
                topic="🔒 Kênh chỉ bấm nút tạo phòng tâm sự & chủ đề chung — Tự động xóa sạch sau 24 giờ!",
                overwrites=overwrites,
                reason="Khởi tạo kênh sảnh Bot Tâm Sự 24h",
            )
        else:
            try:
                await channel.edit(
                    topic="🔒 Kênh chỉ bấm nút tạo phòng tâm sự & chủ đề chung — Tự động xóa sạch sau 24 giờ!",
                    overwrites=overwrites,
                    reason="Cập nhật khóa quyền kênh sảnh Bot Tâm Sự 24h",
                )
            except discord.Forbidden:
                logger.warning("Bot chưa có quyền Manage Channels để khóa tự động kênh #%s", channel_name)

        # Tìm bảng nút điều khiển đã ghim sẵn trên kênh (để khi GitHub Actions chuyển ca không bị đăng lại bảng mới!)
        panel_msg = None
        try:
            pins = await channel.pins()
            for p in pins:
                if self.user and p.author.id == self.user.id and p.embeds:
                    panel_msg = p
                    break
        except Exception:
            pass

        if panel_msg is None:
            async for m in channel.history(limit=15):
                if self.user and m.author.id == self.user.id and m.components:
                    panel_msg = m
                    break

        if panel_msg is None:
            panel_msg = await channel.send(
                embed=build_lobby_embed(), view=LobbyPanelView(self)
            )
            try:
                await panel_msg.pin()
            except Exception:
                pass
        else:
            await panel_msg.edit(embed=build_lobby_embed(), view=LobbyPanelView(self))

        self.store.set_lobby(guild.id, channel.id, panel_msg.id)
        return channel

    async def start_confession_thread(
        self,
        interaction: discord.Interaction,
        mode: str,
        custom_note: str = "",
    ) -> None:
        if not isinstance(interaction.channel, discord.TextChannel) or not interaction.guild:
            await interaction.response.send_message(
                "Hãy bấm nút từ kênh sảnh chính nha ní ơi!", ephemeral=True
            )
            return

        await interaction.response.defer(ephemeral=True)
        try:
            user_name = interaction.user.display_name[:25]

            if mode == "private":
                thread_name = f"🔒 Tâm sự kín • {user_name}"
                thread = await interaction.channel.create_thread(
                    name=thread_name[:95],
                    type=discord.ChannelType.private_thread,
                    auto_archive_duration=1440,
                    invitable=False,
                    reason=f"Phòng tâm sự kín 24h của {interaction.user}",
                )
                await thread.add_user(interaction.user)
                expires_at = self.store.create_session(
                    thread_id=thread.id,
                    guild_id=interaction.guild.id,
                    lobby_channel_id=interaction.channel.id,
                    owner_id=interaction.user.id,
                    mode="private",
                    ttl_seconds=self.ttl_seconds,
                    topic_title=custom_note,
                )
                welcome = self.ai.instant_welcome_message(
                    mode="private", user_display=user_name, custom_note=custom_note
                )
                header = (
                    f"👋 {interaction.user.mention} — **PHÒNG TÂM SỰ KÍN 1-1**\n"
                    f"⏳ *Phòng này sẽ tự động hủy diệt hoàn toàn vào <t:{expires_at}:R> (<t:{expires_at}:t>)*\n"
                    f"────────────────────────\n{welcome}"
                )
                self.store.add_message(thread.id, "assistant", welcome)
                await thread.send(header, view=ThreadActionView(self))
                await interaction.followup.send(
                    f"🔒 Đã mở phòng kín 1-1 cho bồ rồi nè, nhảy vô đây lẹ đi 👉 {thread.mention} *(Tự xóa sau 24h)*",
                    ephemeral=True,
                )
            else:
                short_topic = custom_note[:45] if custom_note else f"Sới của {user_name}"
                thread_name = f"📢 Tâm sự • {short_topic}"
                thread = await interaction.channel.create_thread(
                    name=thread_name[:95],
                    type=discord.ChannelType.public_thread,
                    auto_archive_duration=1440,
                    reason=f"Phòng tâm sự công khai 24h của {interaction.user}",
                )
                await thread.add_user(interaction.user)
                expires_at = self.store.create_session(
                    thread_id=thread.id,
                    guild_id=interaction.guild.id,
                    lobby_channel_id=interaction.channel.id,
                    owner_id=interaction.user.id,
                    mode="public",
                    ttl_seconds=self.ttl_seconds,
                    topic_title=custom_note,
                )

                note_line = f"> 💬 *{custom_note}*\n" if custom_note else ""
                invite_embed = discord.Embed(
                    description=(
                        f"📢 **{interaction.user.mention}** vừa dựng sới tâm sự chung: {thread.mention}\n"
                        f"{note_line}"
                        f"⏳ Tự bốc hơi <t:{expires_at}:R> — Bấm vào tên luồng để nhảy vô tám chung!"
                    ),
                    color=0x2EC4B6,
                )
                invite_msg = await interaction.channel.send(embed=invite_embed)
                self.store.update_lobby_invite_msg(thread.id, invite_msg.id)

                welcome = self.ai.instant_welcome_message(
                    mode="public", user_display=user_name, custom_note=custom_note
                )
                header = (
                    f"📢 **SỚI TÂM SỰ CHUNG** (Chủ xị: {interaction.user.mention})\n"
                    f"⏳ *Tự động bay màu sạch sẽ vào <t:{expires_at}:R> (<t:{expires_at}:t>)*\n"
                    f"────────────────────────\n{welcome}"
                )
                self.store.add_message(thread.id, "assistant", welcome)
                await thread.send(header, view=ThreadActionView(self))
                await interaction.followup.send(
                    f"📢 Lên sóng rồi nha ní ơi! Cả server đều vô tám chung được tại đây 👉 {thread.mention}",
                    ephemeral=True,
                )
        except Exception as exc:
            logger.exception("Lỗi tạo luồng tâm sự (%s): %s", mode, exc)
            await interaction.followup.send(
                f"⚠️ Úi có lỗi khi mở phòng (`{type(exc).__name__}: {exc}`). Kiểm tra lại quyền tạo luồng của Bot nha ní!",
                ephemeral=True,
            )

    async def start_random_topic_thread(
        self, interaction: discord.Interaction
    ) -> None:
        if not isinstance(interaction.channel, discord.TextChannel) or not interaction.guild:
            await interaction.response.send_message(
                "Hãy bấm nút từ kênh sảnh chính nha ní ơi!", ephemeral=True
            )
            return

        await interaction.response.defer(ephemeral=True)
        try:
            avoid = self.store.recent_topic_titles(interaction.guild.id)
            # Chọn chủ đề siêu tốc (<50ms) để không bao giờ bị timeout nút bấm Discord!
            topic = await self.ai.generate_random_topic(avoid_titles=avoid, fast_only=True)
            title = topic["title"]
            opener = topic["opener"]

            thread = await interaction.channel.create_thread(
                name=f"🎲 Chủ đề 24h • {title}"[:95],
                type=discord.ChannelType.public_thread,
                auto_archive_duration=1440,
                reason=f"Chủ đề chung 24h khởi tạo bởi {interaction.user}",
            )
            await thread.add_user(interaction.user)
            expires_at = self.store.create_session(
                thread_id=thread.id,
                guild_id=interaction.guild.id,
                lobby_channel_id=interaction.channel.id,
                owner_id=interaction.user.id,
                mode="topic",
                ttl_seconds=self.ttl_seconds,
                topic_title=title,
            )

            invite_embed = discord.Embed(
                description=(
                    f"🎲 **CHỦ ĐỀ CHUNG 24H MỚI LÊN SÓNG:** {thread.mention}\n"
                    f"> 🔥 **{title}** (Khởi động bởi {interaction.user.mention})\n"
                    f"⏳ Tự xóa sổ <t:{expires_at}:R> — Nhảy vô chém gió lẹ mấy con giời!"
                ),
                color=0xFF9F1C,
            )
            invite_msg = await interaction.channel.send(embed=invite_embed)
            self.store.update_lobby_invite_msg(thread.id, invite_msg.id)

            header = (
                f"🔥 **CHỦ ĐỀ CHUNG 24H: {title.upper()}** (Người bấm nút: {interaction.user.mention})\n"
                f"⏳ *Đoạn chat này sẽ tự xóa vĩnh viễn vào <t:{expires_at}:R> (<t:{expires_at}:t>)*\n"
                f"────────────────────────\n{opener}"
            )
            self.store.add_message(thread.id, "assistant", opener)
            await thread.send(header, view=ThreadActionView(self))
            await interaction.followup.send(
                f"🎲 Đã tung chủ đề **{title}** cho cả hội rồi nè! Vào mở bát câu đầu đi ní 👉 {thread.mention}",
                ephemeral=True,
            )
        except Exception as exc:
            logger.exception("Lỗi tạo chủ đề chung: %s", exc)
            await interaction.followup.send(
                f"⚠️ Úi có lỗi khi tạo chủ đề (`{type(exc).__name__}: {exc}`). Thử bấm lại phát nữa nha ní!",
                ephemeral=True,
            )

    async def on_message(self, message: discord.Message) -> None:
        if message.guild and self.store.is_lobby_channel(message.channel.id):
            if message.type in (
                discord.MessageType.pins_add,
                discord.MessageType.thread_created,
            ):
                try:
                    await message.delete()
                except Exception:
                    pass
                return

            if not message.author.bot:
                if message.content.strip().startswith("!setup_tamsu"):
                    await self.process_commands(message)
                    try:
                        await message.delete()
                    except Exception:
                        pass
                    return
                try:
                    await message.delete()
                except Exception:
                    pass
                return

        if message.author.bot:
            return

        await self.process_commands(message)

        if isinstance(message.channel, discord.Thread):
            sess = await self.ensure_thread_session_loaded(message.channel)
            if not sess:
                return

            await self.hydrate_history_if_empty(message.channel)

            clean_text = message.clean_content.strip()
            if not clean_text and message.attachments:
                clean_text = "(Đã gửi hình ảnh / tệp đính kèm)"
            if not clean_text:
                return

            formatted_user_line = f"[{message.author.display_name}]: {clean_text}"
            self.store.add_message(message.channel.id, "user", formatted_user_line)

            prev_task = self._pending_tasks.get(message.channel.id)
            if prev_task and not prev_task.done():
                prev_task.cancel()

            self._pending_tasks[message.channel.id] = asyncio.create_task(
                self._debounced_reply(message.channel, sess)
            )

    async def _debounced_reply(
        self, thread: discord.Thread, sess: dict[str, object]
    ) -> None:
        try:
            await asyncio.sleep(1.2)
        except asyncio.CancelledError:
            return

        lock = self._thread_locks.setdefault(thread.id, asyncio.Lock())
        async with lock:
            try:
                async with thread.typing():
                    history = self.store.get_history(thread.id, limit=24)
                    reply = await self.ai.generate_reply(
                        history=history,
                        mode=str(sess.get("mode") or "public"),
                        topic_hint=str(sess.get("topic_title") or ""),
                    )
                self.store.add_message(thread.id, "assistant", reply)
                await thread.send(reply)
            except discord.NotFound:
                self.store.delete_session(thread.id)
            except Exception as exc:
                logger.error("Lỗi khi phản hồi trong thread %s: %s", thread.id, exc)

    async def destroy_thread_session(
        self, thread_id: int, sess: Optional[dict[str, object]] = None
    ) -> None:
        if sess is None:
            sess = self.store.get_session(thread_id)

        if sess and sess.get("lobby_channel_id"):
            try:
                lobby_ch = self.get_channel(int(sess["lobby_channel_id"])) or await self.fetch_channel(
                    int(sess["lobby_channel_id"])
                )
                if isinstance(lobby_ch, discord.TextChannel):
                    if sess.get("lobby_invite_msg_id"):
                        inv_msg = await lobby_ch.fetch_message(int(sess["lobby_invite_msg_id"]))
                        await inv_msg.delete()
                    else:
                        # Tìm thẻ mời chứa link <#thread_id> nếu vừa chuyển ca trên GitHub Actions
                        mention_tag = f"<#{thread_id}>"
                        async for m in lobby_ch.history(limit=40):
                            if (
                                self.user
                                and m.author.id == self.user.id
                                and m.embeds
                                and mention_tag in (m.embeds[0].description or "")
                            ):
                                await m.delete()
                                break
            except Exception:
                pass

        try:
            th = self.get_channel(thread_id) or await self.fetch_channel(thread_id)
            if isinstance(th, discord.Thread):
                try:
                    await th.delete()
                    logger.info("Đã xóa vĩnh viễn luồng chat 24h: %s", thread_id)
                except discord.Forbidden:
                    # Dự phòng nếu vai trò của Bot chưa có quyền Manage Threads: xóa tin của Bot và đóng/ẩn luồng khỏi cột trái
                    async for m in th.history(limit=100):
                        if self.user and m.author.id == self.user.id:
                            try:
                                await m.delete()
                            except Exception:
                                pass
                    await th.edit(archived=True)
                    logger.info("Đã đóng & ẩn luồng chat 24h (thiếu quyền Manage Threads): %s", thread_id)
        except discord.NotFound:
            pass
        except Exception as exc:
            logger.warning("Không thể xóa thread %s: %s", thread_id, exc)

        self.store.delete_session(thread_id)
        self._thread_locks.pop(thread_id, None)
        self._pending_tasks.pop(thread_id, None)

    @tasks.loop(seconds=30)
    async def cleanup_loop(self) -> None:
        # Tự động dựng kênh sảnh ngay khi người dùng vừa cấp quyền Administrator cho Bot
        for guild in self.guilds:
            if not self.store.get_lobby(guild.id):
                try:
                    lobby_ch = await self.ensure_lobby_channel(guild, self.default_lobby_name)
                    await self.recover_existing_threads(guild, lobby_ch)
                    logger.info("Đã tự động tạo thành công kênh sảnh #%s tại %s!", lobby_ch.name, guild.name)
                except discord.Forbidden:
                    pass
                except Exception as exc:
                    logger.debug("Chờ cấp quyền tạo sảnh ở %s: %s", guild.name, exc)

        now = int(time.time())

        for sess in self.store.get_due_warnings(now, warn_before_sec=900):
            tid = int(sess["thread_id"])
            self.store.mark_warned(tid)
            try:
                th = self.get_channel(tid) or await self.fetch_channel(tid)
                if isinstance(th, discord.Thread):
                    await th.send(
                        f"⏰ **CẢNH BÁO TỰ HỦY:** Ê mấy ní ơi, phòng này chỉ còn **15 phút** nữa là tròn 24 tiếng "
                        f"và sẽ tự nổ tung bay sạch mọi tin nhắn (<t:{sess['expires_at']}:R>)! Muốn dặn dò chốt hạ gì thì gõ lẹ đê! 💣"
                    )
            except Exception:
                pass

        for sess in self.store.get_expired_sessions(now):
            await self.destroy_thread_session(int(sess["thread_id"]), sess)

    @cleanup_loop.before_loop
    async def before_cleanup(self) -> None:
        await self.wait_until_ready()


def create_bot_from_env(max_run_minutes: Optional[int] = None) -> tuple[TamSuBot, str]:
    load_dotenv(ROOT_DIR / ".env")
    token = os.getenv("DISCORD_BOT_TOKEN", "").strip()
    gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
    gemini_model = os.getenv("GEMINI_MODEL", "gemini-3-flash-preview").strip()
    openai_key = os.getenv("OPENAI_API_KEY", "").strip()
    openai_model = os.getenv("OPENAI_MODEL", "gpt-4.1-mini").strip()
    lobby_name = os.getenv("LOBBY_CHANNEL_NAME", "goc-tam-su").strip()
    ttl_hours = float(os.getenv("SESSION_TTL_HOURS", "24"))

    store = SessionStore(DB_PATH)
    ai = GeminiPersonaEngine(
        api_key=gemini_key,
        preferred_model=gemini_model,
        openai_api_key=openai_key,
        openai_model=openai_model,
    )
    bot = TamSuBot(
        store=store,
        ai=ai,
        ttl_hours=ttl_hours,
        default_lobby_name=lobby_name,
        max_run_minutes=max_run_minutes,
    )

    @bot.tree.command(
        name="setup_tamsu",
        description="Tạo (hoặc làm mới) kênh sảnh Tâm Sự khóa chat chỉ hiện các nút chức năng",
    )
    @app_commands.describe(ten_kenh="Tên kênh sảnh muốn tạo (mặc định: goc-tam-su)")
    async def setup_tamsu_slash(
        interaction: discord.Interaction, ten_kenh: Optional[str] = None
    ) -> None:
        if not interaction.guild:
            return
        await interaction.response.defer(ephemeral=True)
        target_name = (ten_kenh or bot.default_lobby_name).strip().lower().replace(" ", "-")
        ch = await bot.ensure_lobby_channel(interaction.guild, target_name)
        await interaction.followup.send(
            f"✅ Xong rồi đại ca! Kênh sảnh tâm sự đã lên sóng và khóa chat người thường tại {ch.mention}!",
            ephemeral=True,
        )

    return bot, token


def main() -> int:
    parser = argparse.ArgumentParser(description="Hooti Tâm Sự Discord Bot")
    parser.add_argument(
        "--max-run-minutes",
        type=int,
        default=None,
        help="Tự động thoát sạch sau N phút (dùng cho luân phiên ca chạy 24/7 trên GitHub Actions)",
    )
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
        datefmt="%H:%M:%S",
    )
    bot, token = create_bot_from_env(max_run_minutes=args.max_run_minutes)
    if not token or "YOUR_DISCORD_BOT_TOKEN" in token:
        logging.error(
            "Chưa có DISCORD_BOT_TOKEN! Hãy thêm DISCORD_BOT_TOKEN và GEMINI_API_KEY vào GitHub Secrets (hoặc file .env)."
        )
        return 1

    bot.run(token, log_handler=None)
    return 0


if __name__ == "__main__":
    sys.exit(main())
