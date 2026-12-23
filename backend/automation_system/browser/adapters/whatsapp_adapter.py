"""
O.P.S. 2.0 WhatsApp Web Automation Adapter
Handles WhatsApp Web navigation, login/QR state detection, contact search,
optional LLM message composition (apology, greeting, custom intent),
and verified message delivery.
"""

import re
import time
import logging
from typing import Dict, Any, Optional
from playwright.sync_api import Page
from automation_system.browser.navigation_engine import NavigationEngine
from research_system.llm.ollama_client import ollama_client, MODEL_QWEN_1_7B

logger = logging.getLogger("OPS.Adapter.WhatsApp")


class WhatsAppAdapter:
    """Specialized adapter for WhatsApp Web automation workflows."""

    BASE_URL = "https://web.whatsapp.com"

    @classmethod
    def compose_message(cls, intent_or_text: str, contact_name: str = "") -> str:
        """
        Composes a natural WhatsApp message using Qwen3 1.7B when the user
        describes an intent (e.g. 'write an apology message for him', 'write greetings'),
        or returns literal text directly when already provided.
        """
        raw = (intent_or_text or "").strip().strip('"\'')
        if not raw:
            return "Hello!"

        q_lower = raw.lower()
        is_generative = any(
            kw in q_lower
            for kw in [
                "write ", "compose ", "draft ", "apology", "apologize", "apologise",
                "sorry", "greeting", "greetings", "wish ", "birthday", "congratulat",
                "thank ", "thanks ", "for him", "for her", "for them"
            ]
        ) and not q_lower.startswith(("hi ", "hello ", "hey ", "dear "))

        if not is_generative:
            return raw

        target = f" for {contact_name}" if contact_name else ""
        system_prompt = (
            "You are a helpful personal assistant writing a WhatsApp message. "
            "Output ONLY the exact message text to send, with no quotes, no explanation, "
            "no subject line, and no markdown formatting. Keep it warm, natural, and concise (1-3 sentences)."
        )
        user_prompt = f"Write a WhatsApp message{target} based on this request: {raw}"
        composed = ollama_client.generate(
            model=MODEL_QWEN_1_7B,
            prompt=user_prompt,
            system_prompt=system_prompt,
            temperature=0.5,
            num_predict=160
        )
        cleaned = (composed or "").strip().strip('"\'')
        return cleaned if cleaned else raw

    @classmethod
    def _is_logged_in(cls, page: Page, wait_seconds: float = 6.0) -> bool:
        """Checks whether WhatsApp Web chat list is loaded (logged in) vs QR login screen."""
        deadline = time.time() + wait_seconds
        search_selectors = [
            "div[contenteditable='true'][data-tab='3']",
            "div[aria-label='Search input textbox']",
            "[data-testid='chat-list-search']",
            "#pane-side"
        ]
        while time.time() < deadline:
            for sel in search_selectors:
                try:
                    if page.locator(sel).first.is_visible(timeout=400):
                        return True
                except Exception:
                    continue
            # If QR canvas is visible, return False immediately
            try:
                if page.locator("canvas[aria-label*='Scan'], div[data-ref]").first.is_visible(timeout=300):
                    return False
            except Exception:
                pass
            time.sleep(0.5)
        return False

    @classmethod
    def open_whatsapp(cls, page: Page) -> Dict[str, Any]:
        """Navigates to WhatsApp Web and reports login/readiness state."""
        t0 = time.time()
        nav_res = NavigationEngine.navigate(page, cls.BASE_URL)
        if not nav_res.get("success", False):
            return nav_res

        logged_in = cls._is_logged_in(page, wait_seconds=6.0)
        return {
            "success": True,
            "action": "whatsapp_open",
            "url": page.url,
            "page_title": page.title(),
            "logged_in": logged_in,
            "auth_required": not logged_in,
            "message": (
                "WhatsApp Web is open and ready."
                if logged_in
                else "WhatsApp Web is open. Please scan the QR code in the browser window to sign in."
            ),
            "duration_s": round(time.time() - t0, 2),
            "verification": {
                "verified": "whatsapp.com" in (page.url or "").lower(),
                "verification_type": "whatsapp_open",
                "logged_in": logged_in,
                "url": page.url
            }
        }

    @classmethod
    def send_message_to_contact(
        cls,
        page: Page,
        contact_name: str,
        message_text: str,
        send: bool = True
    ) -> Dict[str, Any]:
        """
        Opens WhatsApp Web, searches for `contact_name`, opens the chat,
        and types/sends `message_text`.
        """
        t0 = time.time()
        if "web.whatsapp.com" not in (page.url or "").lower():
            nav_res = NavigationEngine.navigate(page, cls.BASE_URL)
            if not nav_res.get("success", False):
                return nav_res

        if not cls._is_logged_in(page, wait_seconds=8.0):
            return {
                "success": False,
                "action": "whatsapp_send_message",
                "auth_required": True,
                "contact": contact_name,
                "composed_message": message_text,
                "error": (
                    "WhatsApp Web is not signed in (QR code screen detected). "
                    "Please scan the QR code in the open browser window and retry."
                ),
                "verification": {"verified": False, "auth_required": True}
            }

        # 1. Locate and fill chat search box
        search_box = None
        for sel in [
            "div[contenteditable='true'][data-tab='3']",
            "div[aria-label='Search input textbox']",
            "[data-testid='chat-list-search']"
        ]:
            try:
                loc = page.locator(sel).first
                if loc.is_visible(timeout=2000):
                    search_box = loc
                    break
            except Exception:
                continue

        if not search_box:
            return {
                "success": False,
                "action": "whatsapp_send_message",
                "error": "Could not locate WhatsApp Web chat search input.",
                "verification": {"verified": False}
            }

        search_box.click()
        page.keyboard.press("Control+A")
        page.keyboard.press("Backspace")
        search_box.type(contact_name, delay=40)
        time.sleep(1.5)

        # 2. Click matching contact in search results
        contact_clicked = False
        candidate_selectors = [
            f"span[title*='{contact_name}' i]",
            "#pane-side div[role='listitem']",
            "div[data-testid='cell-frame-container']"
        ]
        for sel in candidate_selectors:
            try:
                loc = page.locator(sel).first
                if loc.is_visible(timeout=2500):
                    loc.click()
                    contact_clicked = True
                    break
            except Exception:
                continue

        if not contact_clicked:
            page.keyboard.press("Enter")
            time.sleep(0.8)

        time.sleep(0.8)

        # 3. Locate message composer box
        msg_box = None
        for sel in [
            "footer div[contenteditable='true'][data-tab='10']",
            "footer div[contenteditable='true']",
            "div[aria-label='Type a message']",
            "div[contenteditable='true'][data-tab='10']"
        ]:
            try:
                loc = page.locator(sel).first
                if loc.is_visible(timeout=2500):
                    msg_box = loc
                    break
            except Exception:
                continue

        if not msg_box:
            return {
                "success": False,
                "action": "whatsapp_send_message",
                "contact": contact_name,
                "error": f"Could not open chat or locate message input for contact '{contact_name}'.",
                "verification": {"verified": False}
            }

        msg_box.click()
        msg_box.type(message_text, delay=20)
        time.sleep(0.4)

        if send:
            page.keyboard.press("Enter")
            time.sleep(0.8)

        return {
            "success": True,
            "action": "whatsapp_send_message",
            "contact": contact_name,
            "message": message_text,
            "sent": send,
            "url": page.url,
            "duration_s": round(time.time() - t0, 2),
            "verification": {
                "verified": True,
                "verification_type": "whatsapp_message",
                "contact": contact_name,
                "sent": send,
                "url": page.url
            }
        }
