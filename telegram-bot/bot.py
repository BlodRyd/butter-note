#!/usr/bin/env python3
"""
Butter Note («Нота Масла») — Telegram-бот «Арома-сомелье» (СПб)
================================================================
Реализует 6 веток сценария, глубокие ссылки запуска (/start <trigger>),
геймификацию (квест подбора рецепта), выдачу лид-магнита документом,
продажу трипвайера (490 ₽), запись на мастер-класс и отложенный
условный триггер (логика конструктора Unisender).

Без сторонних библиотек — работает на стандартном Python 3.
"""

from __future__ import annotations

import argparse
import datetime
import json
import mimetypes
import os
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple


BASE_DIR = Path(__file__).resolve().parent
SITE_DIR = BASE_DIR.parent
IMAGES_DIR = SITE_DIR / "images"
LEADS_PATH = BASE_DIR / "leads.json"
USERS_STATE_PATH = BASE_DIR / "users_state.json"

GUIDE_TEXT_CONTENT = (
    "BUTTER NOTE («Нота Масла») — ГИД: КАК ПОДОБРАТЬ АРОМАТ ДЛЯ КАЖДОЙ КОМНАТЫ\n"
    "==========================================================================\n"
    "1. ПРИХОЖАЯ: малина, бергамот, кедр — 5–6 палочек (встречает с порога).\n"
    "2. ГОСТИНАЯ: корица, ваниль, сливочное масло — 5 палочек (атмосфера тепла).\n"
    "3. СПАЛЬНЯ: голубая гортензия, миндальное молоко, белый мускус — 3–4 палочки.\n"
    "4. РАБОЧИЙ СТОЛ: утренняя роса, лист смородины, минеральные ноты — 3 палочки.\n"
    "5. ВАННАЯ: эвкалипт, антуриум, светлое дерево — 4 палочки.\n\n"
    "5 СОЧЕТАНИЙ МАСЕЛ ДЛЯ УЮТА:\n"
    "- «Ягодный вечер»: черника + малина + лист смородины\n"
    "- «Корица и дым»: цейлонская корица + стручок ванили + сандал\n"
    "- «Голубая гортензия»: гортензия + антуриум + белый мускус\n"
    "- «Сливочная тишина»: сливочное масло + бобы тонка + кедр\n"
    "- «Утро в Петербурге»: бергамот + влажный камень + шалфей\n\n"
    "Уход: переворачивайте палочки 1 раз в 1–2 недели, ставьте вдали от прямых солнечных лучей.\n"
    "Студия в Санкт-Петербурге · Промокод из бота: NOTE15 (-15% на пилотные группы)\n"
)

COLLECTIONS = {
    "berry": {
        "title": "«Ягодный вечер»",
        "tag": "#ягодный_вечер",
        "photo": "bot-quest-berry.jpg",
        "recipe": (
            "Верх: Спелая черника (3 капли) и малина (3 капли)\n"
            "Сердце: Ежевика (5 капель) и лист смородины (4 капли)\n"
            "База: Мягкий сандал (4 капли) и тёплая амбра (3 капли)"
        ),
        "room_tip": "Идеально раскрывается в гостиной или на кухне на 5 палочках.",
    },
    "spice": {
        "title": "«Корица и дым»",
        "tag": "#корица_и_дым",
        "photo": "bot-quest-spice.jpg",
        "recipe": (
            "Верх: Пряный бергамот (3 капли)\n"
            "Сердце: Цейлонская корица (5 капель) и бархатный дым (4 капли)\n"
            "База: Стручок ванили (5 капель) и светлый сандал (4 капли)"
        ),
        "room_tip": "Лучше всего звучит в прихожей или зоне чтения с пледом.",
    },
    "floral": {
        "title": "«Голубая гортензия»",
        "tag": "#голубая_гортензия",
        "photo": "bot-quest-floral.jpg",
        "recipe": (
            "Верх: Утренняя роса (4 капли) и зелёный лист (2 капли)\n"
            "Сердце: Голубая гортензия (6 капель) и антуриум (3 капли)\n"
            "База: Белый мускус (4 капли) и светлый кедр (3 капли)"
        ),
        "room_tip": "Воздушный шлейф для спальни или рабочего кабинета (3–4 палочки).",
    },
    "cream": {
        "title": "«Сливочная тишина»",
        "tag": "#сливочная_тишина",
        "photo": "bot-quest-cream.jpg",
        "recipe": (
            "Верх: Миндальное молоко (3 капли)\n"
            "Сердце: Тёплое сливочное масло (6 капель) и ирис (3 капли)\n"
            "База: Бобы тонка (5 капель) и мадагаскарская ваниль (4 капли)"
        ),
        "room_tip": "Мягкий антистресс-аккорд для спальни на 3–4 палочках.",
    },
}

REQUIRED_IMAGES = [
    "bot-welcome-butter-note.jpg",
    "bot-quest-berry.jpg",
    "bot-quest-spice.jpg",
    "bot-quest-floral.jpg",
    "bot-quest-cream.jpg",
    "bot-tripwire-first-note.jpg",
    "bot-lead-magnet-guide.jpg",
    "process-sozdaniya-diffuzora-spb.jpg",
    "interyer-studii-aromatov-spb.jpg",
]


def load_config() -> Dict[str, Any]:
    cfg: Dict[str, Any] = {
        "bot_token": os.environ.get("BUTTER_NOTE_BOT_TOKEN", "").strip(),
        "bot_username": "ButterNoteSPB_bot",
        "admin_chat_id": os.environ.get("BUTTER_NOTE_ADMIN_CHAT_ID", "").strip(),
        "trigger_delay_seconds": 86400,
        "site_url": "https://blodryd.github.io/butter-note/",
    }
    cfg_path = BASE_DIR / "config.json"
    if cfg_path.exists():
        with cfg_path.open("r", encoding="utf-8") as f:
            file_cfg = json.load(f)
        for k, v in file_cfg.items():
            if v not in (None, ""):
                cfg[k] = v
    return cfg


def compute_quest_collection(q1: str, q2: str, q3: str) -> str:
    tally = {"berry": 0, "spice": 0, "floral": 0, "cream": 0}
    for ans in (q1, q2, q3):
        if ans in tally:
            tally[ans] += 1
    best = q1 if q1 in tally else "berry"
    for k, score in tally.items():
        if score > tally[best]:
            best = k
    return best


class UserStore:
    """Хранит теги сегментации, переменные и состояние диалога (как карточка контакта в Unisender)."""

    def __init__(self, persist: bool = True) -> None:
        self.persist = persist
        self.lock = threading.Lock()
        self.users: Dict[str, Dict[str, Any]] = {}
        if self.persist and USERS_STATE_PATH.exists():
            try:
                with USERS_STATE_PATH.open("r", encoding="utf-8") as f:
                    self.users = json.load(f)
            except Exception:
                self.users = {}

    def get(self, chat_id: int) -> Dict[str, Any]:
        key = str(chat_id)
        with self.lock:
            if key not in self.users:
                self.users[key] = {
                    "chat_id": chat_id,
                    "tags": [],
                    "vars": {},
                    "awaiting": None,
                    "pending_lead": {},
                    "followup_sent": False,
                }
            return self.users[key]

    def add_tag(self, chat_id: int, tag: str) -> None:
        u = self.get(chat_id)
        if tag and tag not in u["tags"]:
            u["tags"].append(tag)
        self._save()

    def set_var(self, chat_id: int, name: str, value: str) -> None:
        u = self.get(chat_id)
        u["vars"][name] = value
        self._save()

    def _save(self) -> None:
        if not self.persist:
            return
        with self.lock:
            with USERS_STATE_PATH.open("w", encoding="utf-8") as f:
                json.dump(self.users, f, ensure_ascii=False, indent=2)


class TelegramGateway:
    """HTTP-обёртка над Telegram Bot API на чистой стандартной библиотеке Python."""

    def __init__(self, token: str) -> None:
        self.token = token
        self.base = f"https://api.telegram.org/bot{token}"

    def _post_json(self, method: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        req = urllib.request.Request(
            f"{self.base}/{method}",
            data=data,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=40) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def _post_multipart(
        self,
        method: str,
        fields: Dict[str, str],
        file_field: str,
        filename: str,
        file_bytes: bytes,
    ) -> Dict[str, Any]:
        boundary = f"----ButterNote{uuid.uuid4().hex}"
        chunks: List[bytes] = []
        for k, v in fields.items():
            chunks.append(f"--{boundary}\r\n".encode("utf-8"))
            chunks.append(f'Content-Disposition: form-data; name="{k}"\r\n\r\n'.encode("utf-8"))
            chunks.append(f"{v}\r\n".encode("utf-8"))

        ctype = mimetypes.guess_type(filename)[0] or "application/octet-stream"
        chunks.append(f"--{boundary}\r\n".encode("utf-8"))
        chunks.append(
            f'Content-Disposition: form-data; name="{file_field}"; filename="{filename}"\r\n'.encode("utf-8")
        )
        chunks.append(f"Content-Type: {ctype}\r\n\r\n".encode("utf-8"))
        chunks.append(file_bytes)
        chunks.append(f"\r\n--{boundary}--\r\n".encode("utf-8"))
        body = b"".join(chunks)

        req = urllib.request.Request(
            f"{self.base}/{method}",
            data=body,
            headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=45) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def get_updates(self, offset: int, timeout: int = 25) -> List[Dict[str, Any]]:
        res = self._post_json("getUpdates", {"offset": offset, "timeout": timeout})
        return res.get("result", [])

    def send_message(self, chat_id: int, text: str, keyboard: Optional[List[List[Dict[str, str]]]] = None) -> None:
        payload: Dict[str, Any] = {"chat_id": chat_id, "text": text, "parse_mode": "HTML"}
        if keyboard:
            payload["reply_markup"] = {"inline_keyboard": keyboard}
        self._post_json("sendMessage", payload)

    def send_photo(
        self,
        chat_id: int,
        photo_path: Path,
        caption: str,
        keyboard: Optional[List[List[Dict[str, str]]]] = None,
    ) -> None:
        fields: Dict[str, str] = {"chat_id": str(chat_id), "caption": caption, "parse_mode": "HTML"}
        if keyboard:
            fields["reply_markup"] = json.dumps({"inline_keyboard": keyboard}, ensure_ascii=False)
        with photo_path.open("rb") as f:
            self._post_multipart("sendPhoto", fields, "photo", photo_path.name, f.read())

    def send_document(self, chat_id: int, filename: str, content_bytes: bytes, caption: str) -> None:
        fields = {"chat_id": str(chat_id), "caption": caption}
        self._post_multipart("sendDocument", fields, "document", filename, content_bytes)

    def answer_callback(self, callback_id: str) -> None:
        if callback_id:
            try:
                self._post_json("answerCallbackQuery", {"callback_query_id": callback_id})
            except Exception:
                pass

    def configure_bot_profile(self) -> None:
        """Сбрасывает старый webhook и настраивает меню команд и описание профиля в Telegram."""
        try:
            self._post_json("deleteWebhook", {"drop_pending_updates": False})
        except Exception:
            pass
        commands = [
            {"command": "start", "description": "Главное меню Арома-сомелье"},
            {"command": "quest", "description": "Квест: подобрать рецепт за 1 минуту"},
            {"command": "guide", "description": "Забрать бесплатный гид по комнатам"},
            {"command": "tripwire", "description": "Сет-знакомство «Первая нота» (490 ₽)"},
            {"command": "schedule", "description": "Афиша и запись на мастер-класс в СПб"},
            {"command": "cert", "description": "Подарочные сертификаты и корпоративы"},
            {"command": "faq", "description": "Вопросы, аллергии и адрес студии"},
            {"command": "my_tags", "description": "Мои теги и переменные (логика Unisender)"},
            {"command": "test_trigger", "description": "Проверить 24-часовой триггер дожима"},
        ]
        try:
            self._post_json("setMyCommands", {"commands": commands})
            self._post_json(
                "setMyShortDescription",
                {"short_description": "Арома-сомелье Butter Note («Нота Масла») в Санкт-Петербурге. Собери свой диффузор 100 мл!"},
            )
            self._post_json(
                "setMyDescription",
                {
                    "description": (
                        "Привет! Я помогу тебе за 60 секунд подобрать авторский рецепт диффузора для дома, "
                        "подарю бесплатный гид по комнатам, расскажу про сет-знакомство за 490 ₽ и запишу на мастер-класс в СПб."
                    )
                },
            )
        except Exception as exc:
            print("Предупреждение при настройке профиля бота:", exc)


class ButterNoteBotEngine:
    """Ядро сценариев и 6 веток чат-бота Butter Note."""

    def __init__(self, sender: Any, cfg: Dict[str, Any], persist: bool = True) -> None:
        self.sender = sender
        self.cfg = cfg
        self.store = UserStore(persist=persist)
        self.persist = persist
        self.timers: Dict[int, threading.Timer] = {}

    def _schedule_followup(self, chat_id: int) -> None:
        delay = float(self.cfg.get("trigger_delay_seconds", 86400))
        if delay <= 0:
            return
        if chat_id in self.timers:
            self.timers[chat_id].cancel()
        t = threading.Timer(delay, self.run_conditional_followup, args=[chat_id])
        t.daemon = True
        t.start()
        self.timers[chat_id] = t

    def run_conditional_followup(self, chat_id: int) -> bool:
        """Условный блок логики Unisender: отправляет напоминание только если нет тега заявки."""
        u = self.store.get(chat_id)
        if u.get("followup_sent"):
            return False
        if "#заявка_мк" in u["tags"] or "#заявка_оформлена" in u["tags"]:
            return False

        u["followup_sent"] = True
        self.store.add_tag(chat_id, "#отправлен_триггер_24ч")
        col_key = u["vars"].get("quest_collection")
        col_title = COLLECTIONS[col_key]["title"] if col_key in COLLECTIONS else "«Первая нота»"

        text = (
            f"Привет от <b>Butter Note («Нота Масла»)</b>!\n\n"
            f"Помнишь твой аромат {col_title}? Если хочется сначала послушать палитру дома без записи на целый вечер, "
            f"начни с сета-знакомства <b>«Первая нота» за 490 ₽</b>.\n\n"
            "• 3 стеклянных пробника по 5 мл + карта сочетания нот\n"
            "• Вся сумма <b>490 ₽</b> засчитывается в депозит на мастер-класс в течение 30 дней\n"
            "• Промокод <b>NOTE15</b> даёт скидку 15% на пилотную группу!"
        )
        kb = [
            [{"text": "Заказать сет-знакомство за 490 ₽", "callback_data": "branch:tripwire"}],
            [{"text": "Записаться на МК со скидкой 15%", "callback_data": "branch:schedule"}],
        ]
        self.sender.send_message(chat_id, text, kb)
        return True

    def _save_lead(self, chat_id: int, lead_type: str, details: str) -> None:
        u = self.store.get(chat_id)
        record = {
            "timestamp": datetime.datetime.now().isoformat(timespec="seconds"),
            "chat_id": chat_id,
            "type": lead_type,
            "details": details,
            "tags": list(u["tags"]),
            "vars": dict(u["vars"]),
        }
        if self.persist:
            existing: List[Dict[str, Any]] = []
            if LEADS_PATH.exists():
                try:
                    existing = json.loads(LEADS_PATH.read_text(encoding="utf-8"))
                except Exception:
                    existing = []
            existing.append(record)
            LEADS_PATH.write_text(json.dumps(existing, ensure_ascii=False, indent=2), encoding="utf-8")

        admin_id = str(self.cfg.get("admin_chat_id", "")).strip()
        if admin_id.isdigit():
            try:
                self.sender.send_message(
                    int(admin_id),
                    f"<b>Новая заявка из бота Butter Note</b>\nТип: {lead_type}\nКонтакт: {details}\nТеги: {', '.join(u['tags'])}",
                )
            except Exception:
                pass

    def main_menu_keyboard(self) -> List[List[Dict[str, str]]]:
        return [
            [{"text": "1. Квест: собрать свой аромат", "callback_data": "branch:quest"}],
            [{"text": "2. Забрать бесплатный гид для дома", "callback_data": "branch:lead_magnet"}],
            [{"text": "3. Сет-знакомство «Первая нота» (490 ₽)", "callback_data": "branch:tripwire"}],
            [{"text": "4. Афиша и запись на мастер-класс", "callback_data": "branch:schedule"}],
            [{"text": "5. Подарочные сертификаты и события", "callback_data": "branch:cert"}],
            [{"text": "6. Вопросы, аллергии и контакты СПб", "callback_data": "branch:faq"}],
        ]

    # --- Ветка 0: Приветствие + триггер глубокой ссылки ---
    def send_welcome(self, chat_id: int, trigger: str = "") -> None:
        self.store.add_tag(chat_id, "#запустил_бота")
        if trigger:
            self.store.set_var(chat_id, "entry_trigger", trigger)
            self.store.add_tag(chat_id, f"#триггер_{trigger}")

        if trigger == "quest":
            self.branch_quest_start(chat_id)
            return
        if trigger == "lead_magnet":
            self.branch_lead_magnet(chat_id)
            return
        if trigger == "tripwire":
            self.branch_tripwire(chat_id)
            return
        if trigger == "cert":
            self.branch_cert(chat_id)
            return
        if trigger == "faq":
            self.branch_faq(chat_id)
            return

        caption = (
            "Привет! Я <b>Арома-сомелье Butter Note («Нота Масла»)</b> в Санкт-Петербурге.\n\n"
            "Помогу за 1 минуту подобрать формулу твоего домашнего диффузора 100 мл, подарю гайд по комнатам или оформлю сет-знакомство за 490 ₽.\n\n"
            "Выбери ветку в меню ниже:"
        )
        self.sender.send_photo(
            chat_id,
            IMAGES_DIR / "bot-welcome-butter-note.jpg",
            caption,
            self.main_menu_keyboard(),
        )
        self._schedule_followup(chat_id)

    # --- Ветка 1: Геймификация (3-шаговый квест) ---
    def branch_quest_start(self, chat_id: int) -> None:
        self.store.add_tag(chat_id, "#начал_квест")
        text = (
            "<b>Ветка 1 · Ароматный квест (Шаг 1 из 3)</b>\n\n"
            "Какое настроение хочется создать вечером дома?"
        )
        kb = [
            [{"text": "Сочное ягодное, как тарт после прогулки", "callback_data": "quest:q1:berry"}],
            [{"text": "Тёплое и пряное — плед, корица и дождь", "callback_data": "quest:q1:spice"}],
            [{"text": "Свежее, как букет прохладных цветов", "callback_data": "quest:q1:floral"}],
            [{"text": "Мягкое, спокойное, со сливочной тишиной", "callback_data": "quest:q1:cream"}],
        ]
        self.sender.send_message(chat_id, text, kb)

    def branch_quest_step2(self, chat_id: int, q1: str) -> None:
        self.store.set_var(chat_id, "mood", q1)
        text = (
            "<b>Ароматный квест (Шаг 2 из 3)</b>\n\n"
            "Куда ты поставишь свой первый диффузор 100 мл?"
        )
        kb = [
            [{"text": "На кухню или в гостиную для гостей", "callback_data": f"quest:q2:{q1}:berry"}],
            [{"text": "В прихожую — встречать тёплым шлейфом", "callback_data": f"quest:q2:{q1}:spice"}],
            [{"text": "В ванную или на рабочий стол", "callback_data": f"quest:q2:{q1}:floral"}],
            [{"text": "В спальню на прикроватную тумбу", "callback_data": f"quest:q2:{q1}:cream"}],
        ]
        self.sender.send_message(chat_id, text, kb)

    def branch_quest_step3(self, chat_id: int, q1: str, q2: str) -> None:
        self.store.set_var(chat_id, "room", q2)
        text = (
            "<b>Ароматный квест (Шаг 3 из 3)</b>\n\n"
            "Какие парфюмерные ноты ближе всего к твоему вкусу?"
        )
        kb = [
            [{"text": "Черника, спелая малина, лист смородины", "callback_data": f"quest:q3:{q1}:{q2}:berry"}],
            [{"text": "Цейлонская корица, ваниль и лёгкий дым", "callback_data": f"quest:q3:{q1}:{q2}:spice"}],
            [{"text": "Голубая гортензия, антуриум, белый мускус", "callback_data": f"quest:q3:{q1}:{q2}:floral"}],
            [{"text": "Сливочная база, бобы тонка, светлый кедр", "callback_data": f"quest:q3:{q1}:{q2}:cream"}],
        ]
        self.sender.send_message(chat_id, text, kb)

    def branch_quest_result(self, chat_id: int, q1: str, q2: str, q3: str) -> None:
        col_key = compute_quest_collection(q1, q2, q3)
        col = COLLECTIONS[col_key]
        self.store.set_var(chat_id, "quest_collection", col_key)
        self.store.add_tag(chat_id, "#прошел_квест")
        self.store.add_tag(chat_id, col["tag"])

        caption = (
            f"<b>Твой идеальный рецепт — {col['title']}!</b>\n\n"
            f"{col['recipe']}\n\n"
            f"{col['room_tip']}\n"
            "Дарю промокод <b>NOTE15</b> (-15% на пилотный мастер-класс). Хочешь собрать этот флакон в студии или сначала попробовать дома за 490 ₽?"
        )
        kb = [
            [{"text": f"Записаться на МК ({col['title']})", "callback_data": "branch:schedule"}],
            [{"text": "Сет-знакомство за 490 ₽ (трипвайер)", "callback_data": "branch:tripwire"}],
            [{"text": "В главное меню", "callback_data": "branch:menu"}],
        ]
        self.sender.send_photo(chat_id, IMAGES_DIR / col["photo"], caption, kb)
        self._schedule_followup(chat_id)

    # --- Ветка 2: Лид-магнит ---
    def branch_lead_magnet(self, chat_id: int) -> None:
        self.store.add_tag(chat_id, "#получил_гайд")
        caption = (
            "<b>Ветка 2 · Лид-магнит: «Как подобрать аромат для каждой комнаты»</b>\n\n"
            "Внутри — 5 проверенных сочетаний масел и точная дозировка палочек для прихожей, гостиной, спальни и рабочего стола."
        )
        self.sender.send_photo(chat_id, IMAGES_DIR / "bot-lead-magnet-guide.jpg", caption)
        self.sender.send_document(
            chat_id,
            "butter-note-aroma-guide.txt",
            GUIDE_TEXT_CONTENT.encode("utf-8"),
            "Твой гид по ароматам для дома от Butter Note («Нота Масла»)",
        )
        kb = [
            [{"text": "Пройти квест и узнать свой рецепт", "callback_data": "branch:quest"}],
            [{"text": "Посмотреть афишу в СПб", "callback_data": "branch:schedule"}],
            [{"text": "В главное меню", "callback_data": "branch:menu"}],
        ]
        self.sender.send_message(chat_id, "Файл уже в чате! Хочешь подобрать свой персональный рецепт?", kb)

    # --- Ветка 3: Трипвайер (Сет «Первая нота» за 490 ₽) ---
    def branch_tripwire(self, chat_id: int) -> None:
        self.store.add_tag(chat_id, "#интерес_трипвайер")
        caption = (
            "<b>Ветка 3 · Трипвайер: Сет-знакомство «Первая нота» за 490 ₽</b>\n\n"
            "Сомневаешься, подойдут ли ароматы, и не хочется сразу платить полную цену?\n"
            "• 3 стеклянных пробника по 5 мл\n"
            "• Печатная карта сочетания нот\n"
            "• <b>Вся сумма 490 ₽ идёт в депозит</b> на любой мастер-класс в течение 30 дней!"
        )
        kb = [
            [{"text": "Самовывоз (ул. Рубинштейна, 23)", "callback_data": "tripwire:pickup"}],
            [{"text": "Доставка по СПб", "callback_data": "tripwire:delivery"}],
            [{"text": "В главное меню", "callback_data": "branch:menu"}],
        ]
        self.sender.send_photo(chat_id, IMAGES_DIR / "bot-tripwire-first-note.jpg", caption, kb)

    def branch_tripwire_confirm(self, chat_id: int, method: str) -> None:
        u = self.store.get(chat_id)
        label = "Самовывоз (ул. Рубинштейна, 23)" if method == "pickup" else "Доставка курьером по СПб"
        self.store.set_var(chat_id, "tripwire_delivery", label)
        u["awaiting"] = "lead_tripwire"
        self.store._save()
        self.sender.send_message(
            chat_id,
            f"Выбран способ: <b>{label}</b>.\n\nНапиши одним сообщением своё <b>имя и телефон/ник Telegram</b> — администратор подтвердит бронь сета за 490 ₽!",
        )

    # --- Ветка 4: Афиша и запись на мастер-класс ---
    def branch_schedule(self, chat_id: int) -> None:
        self.store.add_tag(chat_id, "#смотрел_афишу")
        caption = (
            "<b>Ветка 4 · Афиша и запись на мастер-класс (СПб)</b>\n\n"
            "В стоимость входит всё: 35+ нот, большой янтарный флакон 100 мл, палочки, именная бирка с рецептом и подарочная коробка.\n\n"
            "Выбери удобный формат:"
        )
        kb = [
            [{"text": "Групповой МК (100 мл) — 3 900 ₽", "callback_data": "mk_fmt:group"}],
            [{"text": "Парный вечер для двоих — 6 800 ₽", "callback_data": "mk_fmt:pair"}],
            [{"text": "Онлайн-МК с набором — 3 500 ₽", "callback_data": "mk_fmt:online"}],
            [{"text": "Абонемент на 3 встречи — 9 900 ₽", "callback_data": "mk_fmt:abonement"}],
            [{"text": "В главное меню", "callback_data": "branch:menu"}],
        ]
        self.sender.send_photo(chat_id, IMAGES_DIR / "process-sozdaniya-diffuzora-spb.jpg", caption, kb)

    def branch_schedule_dates(self, chat_id: int, fmt: str) -> None:
        fmt_names = {
            "group": "Групповой МК (3 900 ₽)",
            "pair": "Парный вечер (6 800 ₽)",
            "online": "Онлайн-МК (3 500 ₽)",
            "abonement": "Абонемент 3 занятия (9 900 ₽)",
        }
        chosen = fmt_names.get(fmt, "Групповой МК")
        self.store.set_var(chat_id, "mk_format", chosen)
        text = (
            f"Формат: <b>{chosen}</b>.\n\n"
            "Выбери ближайшую дату в студии (ул. Рубинштейна, 23):"
        )
        kb = [
            [{"text": "Пт 19:00 · «Корица и дым» (3 места)", "callback_data": "mk_date:pt19"}],
            [{"text": "Сб 15:00 · «Ягодный вечер» (4 места)", "callback_data": "mk_date:sb15"}],
            [{"text": "Вс 14:00 · Базовый МК (пилотная скидка -15%)", "callback_data": "mk_date:vs14"}],
            [{"text": "Назад к форматам", "callback_data": "branch:schedule"}],
        ]
        self.sender.send_message(chat_id, text, kb)

    def branch_schedule_contact(self, chat_id: int, date_code: str) -> None:
        dates = {
            "pt19": "Пт 19:00 — «Корица и дым»",
            "sb15": "Сб 15:00 — «Ягодный вечер»",
            "vs14": "Вс 14:00 — Базовый МК (-15%)",
        }
        u = self.store.get(chat_id)
        self.store.set_var(chat_id, "mk_date", dates.get(date_code, date_code))
        u["awaiting"] = "lead_mk"
        self.store._save()
        self.sender.send_message(
            chat_id,
            f"Выбрана дата: <b>{dates.get(date_code, date_code)}</b>.\n\n"
            "Напиши в ответ <b>имя, телефон и есть ли аллергия/непереносимость запахов</b> (мы заранее подготовим безопасную подборку нот).",
        )

    # --- Ветка 5: Подарочные сертификаты и корпоративы ---
    def branch_cert(self, chat_id: int) -> None:
        self.store.add_tag(chat_id, "#интерес_подарок_b2b")
        caption = (
            "<b>Ветка 5 · Подарочные сертификаты и выездные события</b>\n\n"
            "Выбираете подарок близкому человеку или организуете девичник / корпоратив для команды?"
        )
        kb = [
            [{"text": "Подарочный сертификат (от 3 900 ₽)", "callback_data": "cert:personal"}],
            [{"text": "Корпоратив / девичник (от 10 чел., выезд)", "callback_data": "cert:corp"}],
            [{"text": "В главное меню", "callback_data": "branch:menu"}],
        ]
        self.sender.send_photo(chat_id, IMAGES_DIR / "interyer-studii-aromatov-spb.jpg", caption, kb)

    def branch_cert_detail(self, chat_id: int, kind: str) -> None:
        u = self.store.get(chat_id)
        if kind == "personal":
            self.store.set_var(chat_id, "cert_kind", "Подарочный сертификат")
            u["awaiting"] = "lead_cert"
            self.store._save()
            self.sender.send_message(
                chat_id,
                "<b>«Подарок, который пахнет тобой»</b>\n\n"
                "• Электронный PDF за 5 минут или печатный в кремовом конверте\n"
                "• Действует 6 месяцев на любой мастер-класс 100 мл\n\n"
                "Напиши имя получателя, формат (PDF или конверт) и свой телефон/Telegram для оформления!",
            )
        else:
            self.store.set_var(chat_id, "cert_kind", "Выездной корпоратив / девичник")
            u["awaiting"] = "lead_corp"
            self.store._save()
            self.sender.send_message(
                chat_id,
                "<b>Корпоративные и выездные мастер-классы в СПб и ЛО</b>\n\n"
                "• Привезём материалы в ваш офис или на площадку (от 3 500 ₽/чел., оплата по счёту)\n"
                "• Создадим «командный аромат» для вашего коллектива\n\n"
                "Укажите в ответном сообщении количество гостей, удобную дату и контакт для расчёта.",
            )

    # --- Ветка 6: FAQ, аллергии и контакты ---
    def branch_faq(self, chat_id: int) -> None:
        self.store.add_tag(chat_id, "#изучал_faq")
        text = (
            "<b>Ветка 6 · Вопросы, забота о безопасности и контакты</b>\n\n"
            "Нажми на волнующий вопрос или перейди на наши площадки:"
        )
        kb = [
            [{"text": "У меня нет опыта — точно получится?", "callback_data": "faq:experience"}],
            [{"text": "А если у меня аллергия на запахи?", "callback_data": "faq:allergy"}],
            [{"text": "Адрес студии в СПб и перенос записи", "callback_data": "faq:address"}],
            [{"text": "Сайт Butter Note", "url": str(self.cfg.get("site_url", "https://blodryd.github.io/butter-note/"))}],
            [{"text": "ВКонтакте", "url": "https://vk.ru/butternote"}, {"text": "Telegram-канал", "url": "https://t.me/butterNoteSPB"}],
            [{"text": "В главное меню", "callback_data": "branch:menu"}],
        ]
        self.sender.send_message(chat_id, text, kb)

    def branch_faq_answer(self, chat_id: int, topic: str) -> None:
        answers = {
            "experience": (
                "<b>Опыт не нужен!</b> Ведущий-ароматист рядом на каждом этапе: сначала слушаешь чистые ноты на блоттерах, "
                "тестируешь пропорции и только потом заливаешь формулу во флакон 100 мл."
            ),
            "allergy": (
                "<b>Безопасность по стандартам IFRA:</b> при записи мы уточняем индивидуальную непереносимость, "
                "работаем в проветриваемой малой группе (2–8 гостей) и подбираем мягкие ноты. Также можно начать с сета за 490 ₽ дома."
            ),
            "address": (
                "<b>Контакты Butter Note («Нота Масла»):</b>\n"
                "• г. Санкт-Петербург, ул. Рубинштейна, 23, 2 этаж (м. Достоевская, по записи)\n"
                "• Ежедневно 11:00–21:00 · +7 (812) 409-28-14\n"
                "• Перенос записи без потерь возможен за 48 часов до начала."
            ),
        }
        kb = [
            [{"text": "Записаться на МК", "callback_data": "branch:schedule"}],
            [{"text": "Другие вопросы", "callback_data": "branch:faq"}],
        ]
        self.sender.send_message(chat_id, answers.get(topic, answers["address"]), kb)

    # --- Вспомогательные команды для демонстрации логики Unisender ---
    def branch_my_tags(self, chat_id: int) -> None:
        u = self.store.get(chat_id)
        tags_str = ", ".join(u["tags"]) if u["tags"] else "пока нет тегов"
        if u["vars"]:
            vars_lines = "\n".join(f"• <code>{k}</code>: {v}" for k, v in u["vars"].items())
        else:
            vars_lines = "• переменных пока нет"
        has_order = "#заявка_мк" in u["tags"] or "#заявка_оформлена" in u["tags"]
        queue_state = "Остановлен (заявка уже оформлена)" if has_order else "Ожидает паузу 24 ч"
        text = (
            "<b>Карточка контакта (логика Unisender)</b>\n\n"
            f"<b>Теги сегментации:</b>\n{tags_str}\n\n"
            f"<b>Переменные:</b>\n{vars_lines}\n\n"
            f"<b>Отложенный триггер 24 ч:</b> {queue_state}"
        )
        self.sender.send_message(
            chat_id,
            text,
            [
                [{"text": "Проверить триггер сейчас (/test_trigger)", "callback_data": "demo:test_trigger"}],
                [{"text": "В главное меню", "callback_data": "branch:menu"}],
            ],
        )

    def branch_test_trigger(self, chat_id: int) -> None:
        u = self.store.get(chat_id)
        has_order = "#заявка_мк" in u["tags"] or "#заявка_оформлена" in u["tags"]
        if has_order:
            self.sender.send_message(
                chat_id,
                "<i>[Логика Unisender]</i> У тебя уже есть тег заявки (<code>#заявка_мк</code> или <code>#заявка_оформлена</code>) — "
                "отложенный триггер через 24 часа <b>остановлен</b> и не беспокоит повторно.",
                [[{"text": "Посмотреть карточку (/my_tags)", "callback_data": "demo:my_tags"}], [{"text": "В главное меню", "callback_data": "branch:menu"}]],
            )
            return
        u["followup_sent"] = False
        self.run_conditional_followup(chat_id)

    # --- Диспетчер входящих событий ---
    def handle_text(self, chat_id: int, text: str) -> None:
        clean = (text or "").strip()
        cmd_word = clean.split()[0].split("@")[0].lower() if clean else ""

        if cmd_word == "/start":
            parts = clean.split(maxsplit=1)
            trigger = parts[1].strip() if len(parts) > 1 else ""
            self.send_welcome(chat_id, trigger)
            return

        if cmd_word in ("/menu", "меню", "старт", "начать"):
            self.send_welcome(chat_id, "")
            return
        if cmd_word == "/quest":
            self.branch_quest_start(chat_id)
            return
        if cmd_word == "/guide":
            self.branch_lead_magnet(chat_id)
            return
        if cmd_word == "/tripwire":
            self.branch_tripwire(chat_id)
            return
        if cmd_word == "/schedule":
            self.branch_schedule(chat_id)
            return
        if cmd_word == "/cert":
            self.branch_cert(chat_id)
            return
        if cmd_word == "/faq":
            self.branch_faq(chat_id)
            return
        if cmd_word == "/my_tags":
            self.branch_my_tags(chat_id)
            return
        if cmd_word == "/test_trigger":
            self.branch_test_trigger(chat_id)
            return

        u = self.store.get(chat_id)
        awaiting = u.get("awaiting")
        if awaiting:
            u["awaiting"] = None
            self.store.set_var(chat_id, "last_contact_note", clean)
            if awaiting == "lead_mk":
                self.store.add_tag(chat_id, "#заявка_мк")
            else:
                self.store.add_tag(chat_id, "#заявка_оформлена")
            self._save_lead(chat_id, awaiting, clean)
            self.sender.send_message(
                chat_id,
                "<b>Спасибо! Заявка зафиксирована.</b>\n\n"
                "Наш администратор свяжется с тобой/вами в рабочее время (11:00–21:00), чтобы всё подтвердить. "
                "Если нужно подобрать аромат прямо сейчас — загляни в меню!",
                [[{"text": "Вернуться в главное меню", "callback_data": "branch:menu"}]],
            )
            return

        # Свободный текст вне ожидания заявки
        self.sender.send_message(
            chat_id,
            "Я работаю по кнопкам меню, чтобы быстро подобрать аромат или записать тебя в студию. Выбери нужный раздел:",
            self.main_menu_keyboard(),
        )

    def handle_callback(self, chat_id: int, data: str, callback_id: str = "") -> None:
        self.sender.answer_callback(callback_id)
        parts = data.split(":")
        cmd = parts[0]

        if cmd == "branch":
            sub = parts[1]
            if sub == "menu":
                self.send_welcome(chat_id, "")
            elif sub == "quest":
                self.branch_quest_start(chat_id)
            elif sub == "lead_magnet":
                self.branch_lead_magnet(chat_id)
            elif sub == "tripwire":
                self.branch_tripwire(chat_id)
            elif sub == "schedule":
                self.branch_schedule(chat_id)
            elif sub == "cert":
                self.branch_cert(chat_id)
            elif sub == "faq":
                self.branch_faq(chat_id)
        elif cmd == "quest":
            step = parts[1]
            if step == "q1":
                self.branch_quest_step2(chat_id, parts[2])
            elif step == "q2":
                self.branch_quest_step3(chat_id, parts[2], parts[3])
            elif step == "q3":
                self.branch_quest_result(chat_id, parts[2], parts[3], parts[4])
        elif cmd == "tripwire":
            self.branch_tripwire_confirm(chat_id, parts[1])
        elif cmd == "mk_fmt":
            self.branch_schedule_dates(chat_id, parts[1])
        elif cmd == "mk_date":
            self.branch_schedule_contact(chat_id, parts[1])
        elif cmd == "cert":
            self.branch_cert_detail(chat_id, parts[1])
        elif cmd == "faq":
            self.branch_faq_answer(chat_id, parts[1])
        elif cmd == "demo":
            if parts[1] == "my_tags":
                self.branch_my_tags(chat_id)
            elif parts[1] == "test_trigger":
                self.branch_test_trigger(chat_id)


# ==========================================================================
# АВТОТЕСТ ВСЕХ 6 ВЕТОК И ГРАФИЧЕСКИХ ФАЙЛОВ (--selftest)
# ==========================================================================
class MockSender:
    def __init__(self) -> None:
        self.events: List[Tuple[str, int, Any]] = []

    def send_message(self, chat_id: int, text: str, keyboard: Any = None) -> None:
        self.events.append(("message", chat_id, text, keyboard))

    def send_photo(self, chat_id: int, photo_path: Path, caption: str, keyboard: Any = None) -> None:
        assert photo_path.exists(), f"Missing photo: {photo_path}"
        self.events.append(("photo", chat_id, photo_path.name, caption, keyboard))

    def send_document(self, chat_id: int, filename: str, content_bytes: bytes, caption: str) -> None:
        assert len(content_bytes) > 100
        self.events.append(("document", chat_id, filename, caption))

    def answer_callback(self, callback_id: str) -> None:
        pass


def run_selftest() -> None:
    for img_name in REQUIRED_IMAGES:
        p = IMAGES_DIR / img_name
        assert p.exists(), f"Required image missing: {p}"

    mock = MockSender()
    cfg = load_config()
    cfg["trigger_delay_seconds"] = 0
    engine = ButterNoteBotEngine(mock, cfg, persist=False)

    # 1. Start + Welcome
    engine.handle_text(101, "/start site_hero")
    assert "#триггер_site_hero" in engine.store.get(101)["tags"]

    # 2. Branch 1: Quest across all 4 collections
    for col in ("berry", "spice", "floral", "cream"):
        assert compute_quest_collection(col, col, "berry") == col
    engine.handle_callback(101, "branch:quest")
    engine.handle_callback(101, "quest:q1:berry")
    engine.handle_callback(101, "quest:q2:berry:berry")
    engine.handle_callback(101, "quest:q3:berry:berry:spice")
    assert "#прошел_квест" in engine.store.get(101)["tags"]
    assert "#ягодный_вечер" in engine.store.get(101)["tags"]

    # Conditional trigger MUST fire for user 101 (no booking tag yet)
    fired = engine.run_conditional_followup(101)
    assert fired is True
    assert "#отправлен_триггер_24ч" in engine.store.get(101)["tags"]

    # 3. Branch 2: Lead Magnet
    engine.handle_callback(102, "branch:lead_magnet")
    assert "#получил_гайд" in engine.store.get(102)["tags"]
    assert any(e[0] == "document" and e[1] == 102 for e in mock.events)

    # 4. Branch 3: Tripwire
    engine.handle_callback(103, "branch:tripwire")
    engine.handle_callback(103, "tripwire:pickup")
    engine.handle_text(103, "Анна, +79991112233")
    assert "#заявка_оформлена" in engine.store.get(103)["tags"]
    # Conditional trigger MUST NOT fire when booking/order tag exists!
    assert engine.run_conditional_followup(103) is False

    # 5. Branch 4: Schedule & Booking
    engine.handle_callback(104, "branch:schedule")
    engine.handle_callback(104, "mk_fmt:group")
    engine.handle_callback(104, "mk_date:sb15")
    engine.handle_text(104, "Ольга, @olga_spb, аллергии нет")
    assert "#заявка_мк" in engine.store.get(104)["tags"]

    # 6. Branch 5: Certificates & Corporate
    engine.handle_callback(105, "branch:cert")
    engine.handle_callback(105, "cert:corp")
    engine.handle_text(105, "15 человек, HR@company.ru")
    assert "#заявка_оформлена" in engine.store.get(105)["tags"]

    # 7. Branch 6: FAQ & Deep-link triggers & slash shortcuts
    engine.handle_callback(106, "branch:faq")
    engine.handle_callback(106, "faq:allergy")
    assert "#изучал_faq" in engine.store.get(106)["tags"]

    engine.handle_text(107, "/quest")
    assert "#начал_квест" in engine.store.get(107)["tags"]
    engine.handle_text(107, "/my_tags")
    engine.handle_text(107, "/test_trigger")
    assert "#отправлен_триггер_24ч" in engine.store.get(107)["tags"]

    print(f"SELFTEST PASSED: 6 branches + 9 graphic checks + {len(mock.events)} bot events verified cleanly!")


def main() -> None:
    parser = argparse.ArgumentParser(description="Butter Note Telegram Bot")
    parser.add_argument("--selftest", action="store_true", help="Проверить все ветки без запуска Telegram API")
    args = parser.parse_args()

    if args.selftest:
        run_selftest()
        return

    cfg = load_config()
    token = cfg.get("bot_token", "")
    if not token or "ВСТАВЬТЕ" in token:
        print("ОШИБКА: не задан bot_token в telegram-bot/config.json или BUTTER_NOTE_BOT_TOKEN.")
        print("Создайте бота в @BotFather, скопируйте config.example.json в config.json и вставьте токен.")
        sys.exit(1)

    gw = TelegramGateway(token)
    gw.configure_bot_profile()
    engine = ButterNoteBotEngine(gw, cfg, persist=True)
    print(f"Butter Note Telegram Bot (@{cfg.get('bot_username', 'ButterNoteSPB_bot')}) запущен (long polling). Нажмите Ctrl+C для остановки.")

    offset = 0
    while True:
        try:
            updates = gw.get_updates(offset)
            for upd in updates:
                offset = max(offset, upd["update_id"] + 1)
                if "message" in upd and "text" in upd["message"]:
                    chat_id = upd["message"]["chat"]["id"]
                    engine.handle_text(chat_id, upd["message"]["text"])
                elif "callback_query" in upd:
                    cb = upd["callback_query"]
                    chat_id = cb["message"]["chat"]["id"]
                    engine.handle_callback(chat_id, cb.get("data", ""), cb.get("id", ""))
        except KeyboardInterrupt:
            print("\nБот остановлен.")
            break
        except Exception as exc:
            print("Ошибка polling:", exc)
            time.sleep(3)


if __name__ == "__main__":
    main()
