"""
Telegram bot with these features:
  1. /font <text>      -> converts text into several fancy Unicode styles
  2. /autoreact         -> auto-reacts to new messages in the chat with an emoji
  3. /reverse <text>    -> reverses text
  4. /mock <text>       -> aLtErNaTiNg CaSe
  5. /strike <text>     -> s̶t̶r̶i̶k̶e̶t̶h̶r̶o̶u̶g̶h̶ text
  6. /underline <text>  -> u̲n̲d̲e̲r̲l̲i̲n̲e̲d̲ text
  7. /react <emoji>     -> react once to the message you replied to
  8. /wide <text>       -> spaced-out  t e x t
  9. /autochat <mode>   -> auto-chat in canned, AI, or keyword-trigger mode
  10. /autoreply         -> manage keyword triggers for keyword mode

Requires: python-telegram-bot >= 21.0, requests
Install:  pip install python-telegram-bot requests --upgrade

Set your bot token via the BOT_TOKEN environment variable, or edit the
DEFAULT_TOKEN placeholder below. Get a token from @BotFather on Telegram.
"""

import os
import json
import random
import logging

import requests
from telegram import Update, ReactionTypeEmoji
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters,
)

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

BOT_TOKEN = os.environ.get("BOT_TOKEN", "PUT_YOUR_BOT_TOKEN_HERE")
STATE_FILE = "autoreact_state.json"
AUTOCHAT_FILE = "autochat_state.json"

# For AI-mode auto-chat. Get a key from https://console.anthropic.com/
ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY", "")
ANTHROPIC_MODEL = "claude-sonnet-4-6"

# ---------------------------------------------------------------------------
# Font conversion
# ---------------------------------------------------------------------------

# Each map covers A-Z, a-z, 0-9 where the target alphabet supports digits.
_BASE_UPPER = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
_BASE_LOWER = "abcdefghijklmnopqrstuvwxyz"
_BASE_DIGIT = "0123456789"


def _build_map(upper: str, lower: str, digit: str = "") -> dict:
    m = {}
    if upper:
        m.update(dict(zip(_BASE_UPPER, upper)))
    if lower:
        m.update(dict(zip(_BASE_LOWER, lower)))
    if digit:
        m.update(dict(zip(_BASE_DIGIT, digit)))
    return m


FONT_STYLES = {
    "Bold": _build_map(
        "𝐀𝐁𝐂𝐃𝐄𝐅𝐆𝐇𝐈𝐉𝐊𝐋𝐌𝐍𝐎𝐏𝐐𝐑𝐒𝐓𝐔𝐕𝐖𝐗𝐘𝐙",
        "𝐚𝐛𝐜𝐝𝐞𝐟𝐠𝐡𝐢𝐣𝐤𝐥𝐦𝐧𝐨𝐩𝐪𝐫𝐬𝐭𝐮𝐯𝐰𝐱𝐲𝐳",
        "𝟎𝟏𝟐𝟑𝟒𝟓𝟔𝟕𝟖𝟗",
    ),
    "Italic": _build_map(
        "𝐴𝐵𝐶𝐷𝐸𝐹𝐺𝐻𝐼𝐽𝐾𝐿𝑀𝑁𝑂𝑃𝑄𝑅𝑆𝑇𝑈𝑉𝑊𝑋𝑌𝑍",
        "𝑎𝑏𝑐𝑑𝑒𝑓𝑔ℎ𝑖𝑗𝑘𝑙𝑚𝑛𝑜𝑝𝑞𝑟𝑠𝑡𝑢𝑣𝑤𝑥𝑦𝑧",
    ),
    "Bold Italic": _build_map(
        "𝑨𝑩𝑪𝑫𝑬𝑭𝑮𝑯𝑰𝑱𝑲𝑳𝑴𝑵𝑶𝑷𝑸𝑹𝑺𝑻𝑼𝑽𝑾𝑿𝒀𝒁",
        "𝒂𝒃𝒄𝒅𝒆𝒇𝒈𝒉𝒊𝒋𝒌𝒍𝒎𝒏𝒐𝒑𝒒𝒓𝒔𝒕𝒖𝒗𝒘𝒙𝒚𝒛",
    ),
    "Monospace": _build_map(
        "𝙰𝙱𝙲𝙳𝙴𝙵𝙶𝙷𝙸𝙹𝙺𝙻𝙼𝙽𝙾𝙿𝚀𝚁𝚂𝚃𝚄𝚅𝚆𝚇𝚈𝚉",
        "𝚊𝚋𝚌𝚍𝚎𝚏𝚐𝚑𝚒𝚓𝚔𝚕𝚖𝚗𝚘𝚙𝚚𝚛𝚜𝚝𝚞𝚟𝚠𝚡𝚢𝚣",
        "𝟶𝟷𝟸𝟹𝟺𝟻𝟼𝟽𝟾𝟿",
    ),
    "Script": _build_map(
        "𝒜ℬ𝒞𝒟ℰℱ𝒢ℋℐ𝒥𝒦ℒℳ𝒩𝒪𝒫𝒬ℛ𝒮𝒯𝒰𝒱𝒲𝒳𝒴𝒵",
        "𝒶𝒷𝒸𝒹ℯ𝒻ℊ𝒽𝒾𝒿𝓀𝓁𝓂𝓃ℴ𝓅𝓆𝓇𝓈𝓉𝓊𝓋𝓌𝓍𝓎𝓏",
    ),
    "Double-Struck": _build_map(
        "𝔸𝔹ℂ𝔻𝔼𝔽𝔾ℍ𝕀𝕁𝕂𝕃𝕄ℕ𝕆℗𝕈ℝ𝕊𝕋𝕌𝕍𝕎𝕏𝕐ℤ",
        "𝕒𝕓𝕔𝕕𝕖𝕗𝕘𝕙𝕚𝕛𝕜𝕝𝕞𝕟𝕠𝕡𝕢𝕣𝕤𝕥𝕦𝕧𝕨𝕩𝕪𝕫",
        "𝟘𝟙𝟚𝟛𝟜𝟝𝟞𝟟𝟠𝟡",
    ),
    "Circled": _build_map(
        "ⒶⒷⒸⒹⒺⒻⒼⒽⒾⒿⓀⓁⓂⓃⓄⓅⓆⓇⓈⓉⓊⓋⓌⓍⓎⓏ",
        "ⓐⓑⓒⓓⓔⓕⓖⓗⓘⓙⓚⓛⓜⓝⓞⓟⓠⓡⓢⓣⓤⓥⓦⓧⓨⓩ",
        "⓪①②③④⑤⑥⑦⑧⑨",
    ),
    "Fullwidth": _build_map(
        "ABCDEFGHIJKLMNOPQRSTUVWXYZ",  # placeholder, overwritten below
        "abcdefghijklmnopqrstuvwxyz",
    ),
}

# Fullwidth is a fixed codepoint offset (+0xFEE0) for ASCII 0x21-0x7E, easier
# to compute directly rather than hand-typing the table.
def _to_fullwidth(text: str) -> str:
    out = []
    for ch in text:
        code = ord(ch)
        if 0x21 <= code <= 0x7E:
            out.append(chr(code + 0xFEE0))
        elif ch == " ":
            out.append("\u3000")
        else:
            out.append(ch)
    return "".join(out)


def _apply_map(text: str, mapping: dict) -> str:
    return "".join(mapping.get(ch, ch) for ch in text)


def convert_all_styles(text: str) -> dict:
    result = {}
    for name, mapping in FONT_STYLES.items():
        if name == "Fullwidth":
            result[name] = _to_fullwidth(text)
        else:
            result[name] = _apply_map(text, mapping)
    return result


async def font_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("Usage: /font <text>\nExample: /font Hello World")
        return
    text = " ".join(context.args)
    if len(text) > 200:
        await update.message.reply_text("Keep it under 200 characters.")
        return
    styles = convert_all_styles(text)
    lines = [f"{name}: {converted}" for name, converted in styles.items()]
    await update.message.reply_text("\n".join(lines))


# ---------------------------------------------------------------------------
# Text utilities
# ---------------------------------------------------------------------------

async def reverse_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("Usage: /reverse <text>")
        return
    text = " ".join(context.args)
    await update.message.reply_text(text[::-1])


async def mock_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("Usage: /mock <text>")
        return
    text = " ".join(context.args)
    mocked = "".join(
        ch.upper() if i % 2 == 0 else ch.lower() for i, ch in enumerate(text)
    )
    await update.message.reply_text(mocked)


def _combine(text: str, mark: str) -> str:
    return "".join(ch + mark for ch in text)


async def strike_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("Usage: /strike <text>")
        return
    text = " ".join(context.args)
    await update.message.reply_text(_combine(text, "\u0336"))


async def underline_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("Usage: /underline <text>")
        return
    text = " ".join(context.args)
    await update.message.reply_text(_combine(text, "\u0332"))


async def wide_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("Usage: /wide <text>")
        return
    text = " ".join(context.args)
    await update.message.reply_text(" ".join(text))


# ---------------------------------------------------------------------------
# One-shot reaction (reply to a message with /react <emoji>)
# ---------------------------------------------------------------------------

async def react_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message.reply_to_message:
        await update.message.reply_text("Reply to a message with /react <emoji> to react to it.")
        return
    if not context.args:
        await update.message.reply_text("Usage: reply to a message with /react <emoji>")
        return
    emoji = context.args[0]
    try:
        await context.bot.set_message_reaction(
            chat_id=update.effective_chat.id,
            message_id=update.message.reply_to_message.message_id,
            reaction=[ReactionTypeEmoji(emoji=emoji)],
        )
    except Exception as exc:
        logger.warning("Failed one-shot react: %s", exc)
        await update.message.reply_text(f"Couldn't react with {emoji} — is it a valid reaction emoji?")


# ---------------------------------------------------------------------------
# Auto-react
# ---------------------------------------------------------------------------

DEFAULT_REACT_EMOJIS = ["👍", "🔥", "❤️", "😁", "🎉"]

# chat_id -> list[str] of emoji to react with
autoreact_state: dict[int, list[str]] = {}


def load_state():
    global autoreact_state
    if os.path.exists(STATE_FILE):
        try:
            with open(STATE_FILE, "r") as f:
                raw = json.load(f)
            autoreact_state = {int(k): v for k, v in raw.items()}
        except (json.JSONDecodeError, ValueError):
            autoreact_state = {}


def save_state():
    with open(STATE_FILE, "w") as f:
        json.dump(autoreact_state, f)


async def autoreact_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    if not context.args:
        await update.message.reply_text(
            "Usage:\n"
            "/autoreact on [emoji1 emoji2 ...]  - enable (defaults to a small preset if none given)\n"
            "/autoreact off                     - disable"
        )
        return

    mode = context.args[0].lower()
    if mode == "off":
        autoreact_state.pop(chat_id, None)
        save_state()
        await update.message.reply_text("Auto-react disabled for this chat.")
        return

    if mode == "on":
        emojis = context.args[1:] if len(context.args) > 1 else DEFAULT_REACT_EMOJIS
        autoreact_state[chat_id] = emojis
        save_state()
        await update.message.reply_text(
            f"Auto-react enabled. Reacting with: {' '.join(emojis)}"
        )
        return

    await update.message.reply_text("First argument must be 'on' or 'off'.")


async def stopreact_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    autoreact_state.pop(chat_id, None)
    save_state()
    await update.message.reply_text("Auto-react disabled for this chat.")


async def on_new_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id

    # Auto-react (unchanged behavior)
    emojis = autoreact_state.get(chat_id)
    if emojis:
        emoji = random.choice(emojis)
        try:
            await context.bot.set_message_reaction(
                chat_id=chat_id,
                message_id=update.message.message_id,
                reaction=[ReactionTypeEmoji(emoji=emoji)],
            )
        except Exception as exc:
            logger.warning("Failed to react in chat %s: %s", chat_id, exc)

    # Auto-chat
    mode = autochat_state.get(chat_id, "off")
    if mode == "off" or not update.message.text:
        return

    incoming = update.message.text

    if mode == "canned":
        await update.message.reply_text(random.choice(CANNED_REPLIES))

    elif mode == "keyword":
        triggers = keyword_replies.get(chat_id, {})
        lowered = incoming.lower()
        for trigger, response in triggers.items():
            if trigger in lowered:
                await update.message.reply_text(response)
                break

    elif mode == "ai":
        reply = await get_ai_reply(chat_id, incoming)
        if reply:
            await update.message.reply_text(reply)


# ---------------------------------------------------------------------------
# Auto-chat
# ---------------------------------------------------------------------------

CANNED_REPLIES = [
    "Interesting!",
    "Tell me more.",
    "😄",
    "Good point.",
    "I hear you.",
    "That's a mood.",
    "Noted.",
    "Makes sense.",
]

# chat_id -> "off" | "canned" | "ai" | "keyword"
autochat_state: dict[int, str] = {}
# chat_id -> {trigger_lower: response}
keyword_replies: dict[int, dict[str, str]] = {}
# chat_id -> list of {"role": "user"|"assistant", "content": str} for AI mode
conversation_history: dict[int, list[dict]] = {}
MAX_HISTORY_MESSAGES = 20


def load_autochat_state():
    global autochat_state, keyword_replies
    if os.path.exists(AUTOCHAT_FILE):
        try:
            with open(AUTOCHAT_FILE, "r") as f:
                raw = json.load(f)
            autochat_state = {int(k): v for k, v in raw.get("mode", {}).items()}
            keyword_replies = {
                int(k): v for k, v in raw.get("keywords", {}).items()
            }
        except (json.JSONDecodeError, ValueError):
            autochat_state = {}
            keyword_replies = {}


def save_autochat_state():
    with open(AUTOCHAT_FILE, "w") as f:
        json.dump({"mode": autochat_state, "keywords": keyword_replies}, f)


async def autochat_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    if not context.args:
        current = autochat_state.get(chat_id, "off")
        await update.message.reply_text(
            f"Current mode: {current}\n\n"
            "Usage: /autochat <off|canned|ai|keyword>\n"
            "  off     - disable auto-chat\n"
            "  canned  - reply with a random friendly line to every message\n"
            "  ai      - reply using an AI model (needs ANTHROPIC_API_KEY set)\n"
            "  keyword - reply based on triggers you set with /autoreply add"
        )
        return

    mode = context.args[0].lower()
    if mode not in ("off", "canned", "ai", "keyword"):
        await update.message.reply_text("Mode must be one of: off, canned, ai, keyword")
        return

    if mode == "ai" and not ANTHROPIC_API_KEY:
        await update.message.reply_text(
            "AI mode needs an API key. Set the ANTHROPIC_API_KEY environment variable and restart the bot."
        )
        return

    autochat_state[chat_id] = mode
    if mode != "ai":
        conversation_history.pop(chat_id, None)
    save_autochat_state()
    await update.message.reply_text(f"Auto-chat mode set to: {mode}")


async def autoreply_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    if not context.args:
        await update.message.reply_text(
            "Usage:\n"
            "/autoreply add <trigger> <response...>\n"
            "/autoreply remove <trigger>\n"
            "/autoreply list"
        )
        return

    sub = context.args[0].lower()

    if sub == "list":
        triggers = keyword_replies.get(chat_id, {})
        if not triggers:
            await update.message.reply_text("No triggers set for this chat.")
            return
        lines = [f"{t} -> {r}" for t, r in triggers.items()]
        await update.message.reply_text("\n".join(lines))
        return

    if sub == "remove":
        if len(context.args) < 2:
            await update.message.reply_text("Usage: /autoreply remove <trigger>")
            return
        trigger = context.args[1].lower()
        removed = keyword_replies.get(chat_id, {}).pop(trigger, None)
        save_autochat_state()
        if removed is not None:
            await update.message.reply_text(f"Removed trigger: {trigger}")
        else:
            await update.message.reply_text(f"No trigger found: {trigger}")
        return

    if sub == "add":
        if len(context.args) < 3:
            await update.message.reply_text("Usage: /autoreply add <trigger> <response...>")
            return
        trigger = context.args[1].lower()
        response = " ".join(context.args[2:])
        keyword_replies.setdefault(chat_id, {})[trigger] = response
        save_autochat_state()
        await update.message.reply_text(f"Added: '{trigger}' -> '{response}'")
        return

    await update.message.reply_text("First argument must be add, remove, or list.")


async def resetchat_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    conversation_history.pop(chat_id, None)
    await update.message.reply_text("Conversation memory cleared for this chat.")


async def get_ai_reply(chat_id: int, user_text: str) -> str | None:
    """Calls the Anthropic API for a conversational reply, using recent
    chat history so the bot's replies stay coherent across turns."""
    if not ANTHROPIC_API_KEY:
        return None

    history = conversation_history.setdefault(chat_id, [])
    history.append({"role": "user", "content": user_text})
    # Keep only the last N turns so the request stays small and relevant.
    trimmed = history[-MAX_HISTORY_MESSAGES:]

    try:
        response = requests.post(
            "https://api.anthropic.com/v1/messages",
            headers={
                "x-api-key": ANTHROPIC_API_KEY,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json",
            },
            json={
                "model": ANTHROPIC_MODEL,
                "max_tokens": 300,
                "system": "You are a friendly, concise Telegram group chat participant. Keep replies short, casual, and on-topic. Never insult or demean anyone.",
                "messages": trimmed,
            },
            timeout=15,
        )
        response.raise_for_status()
        data = response.json()
        for block in data.get("content", []):
            if block.get("type") == "text":
                reply_text = block["text"]
                history.append({"role": "assistant", "content": reply_text})
                conversation_history[chat_id] = history[-MAX_HISTORY_MESSAGES:]
                return reply_text
        return None
    except requests.RequestException as exc:
        logger.warning("AI reply failed: %s", exc)
        return None


# ---------------------------------------------------------------------------
# Basic commands
# ---------------------------------------------------------------------------

async def start_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Font + Auto-React bot online.\n\n"
        "/font <text> - convert text into fancy Unicode styles\n"
        "/reverse <text> - reverse text\n"
        "/mock <text> - aLtErNaTiNg CaSe\n"
        "/strike <text> - strikethrough text\n"
        "/underline <text> - underlined text\n"
        "/wide <text> - spaced-out text\n"
        "/react <emoji> - reply to a message to react to it once\n"
        "/autoreact on [emojis] - auto-react to new messages\n"
        "/autoreact off - stop auto-reacting\n"
        "/stopreact - shortcut for /autoreact off\n\n"
        "/autochat <off|canned|ai|keyword> - set auto-chat mode\n"
        "/autoreply add <trigger> <response> - set a keyword-mode reply\n"
        "/autoreply remove <trigger> - remove one\n"
        "/autoreply list - show all triggers\n"
        "/resetchat - clear AI conversation memory for this chat"
    )


def build_app() -> Application:
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start_cmd))
    app.add_handler(CommandHandler("help", start_cmd))
    app.add_handler(CommandHandler("font", font_cmd))
    app.add_handler(CommandHandler("reverse", reverse_cmd))
    app.add_handler(CommandHandler("mock", mock_cmd))
    app.add_handler(CommandHandler("strike", strike_cmd))
    app.add_handler(CommandHandler("underline", underline_cmd))
    app.add_handler(CommandHandler("wide", wide_cmd))
    app.add_handler(CommandHandler("react", react_cmd))
    app.add_handler(CommandHandler("autoreact", autoreact_cmd))
    app.add_handler(CommandHandler("stopreact", stopreact_cmd))
    app.add_handler(CommandHandler("autochat", autochat_cmd))
    app.add_handler(CommandHandler("autoreply", autoreply_cmd))
    app.add_handler(CommandHandler("resetchat", resetchat_cmd))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_new_message))
    return app


def main():
    if BOT_TOKEN == "8966667276:AAEzh56rrQy5r3HoSRfDCoN7G4elhA2M5co":
        raise SystemExit(
            "Set your bot token: export BOT_TOKEN=your:8966667276:AAEzh56rrQy5r3HoSRfDCoN7G4elhA2M5co (get one from @BotFather)"
        )
    load_state()
    load_autochat_state()
    app = build_app()
    logger.info("Bot starting...")
    app.run_polling()


if __name__ == "__main__":
    main()