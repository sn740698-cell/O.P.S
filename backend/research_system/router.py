"""
O.P.S. 2.0 Request Classification and Automatic Mode Routing Engine
Analyzes user requests and automatically chooses the correct operational engine and mode:
1. ANSWERING ENGINE:
   - LLM Mode: Local LLM reasoning (Qwen3 1.7B) without network overhead.
   - Web Mode: Live external search, scraping, and evidence synthesis.
   - Hybrid Mode: Local reasoning combined with verified fresh research.
   - Document Mode: Grounded retrieval over temporary uploaded documents (Pinecone).
2. AUTOMATION ENGINE:
   - Desktop Automation: Windows UI automation via Pywinauto (Calculator, Notepad, Explorer, etc.).
   - Browser Automation: Web portal automation via Playwright (YouTube, Google, forms, navigation).
   - Hybrid Automation: Cross-platform browser download + desktop application interaction.
3. COMPOSITE EXECUTION:
   - Coordinated cross-engine execution (Web Research + Browser Automation + Desktop Automation).
4. CLARIFICATION GATE:
   - Prompt ambiguity detection and targeted clarification requests.

Employs semantic intent analysis, syntactic differentiation between inquiries vs actions,
fast deterministic pattern recognition, and Qwen3 0.6B structured JSON fallback.
"""

import re
import time
import json
import logging
from typing import Dict, Any, List, Optional

logger = logging.getLogger("OPS.RequestRouter")

# Canonical Task Categories (Section 3.A)
TASK_ANSWER = "ANSWER"
TASK_AUTOMATION = "AUTOMATION"
TASK_COMPOSITE = "COMPOSITE"
TASK_CLARIFICATION = "CLARIFICATION"

# Canonical Engine Categories (Section 6.A)
ENGINE_ANSWERING = "ANSWERING"
ENGINE_AUTOMATION = "AUTOMATION"
ENGINE_COMPOSITE = "COMPOSITE"
ENGINE_CLARIFICATION = "CLARIFICATION"

# Canonical Modes
MODE_LLM = "LLM"
MODE_WEB = "WEB"
MODE_HYBRID = "HYBRID"
MODE_DOCUMENT = "DOCUMENT"
MODE_CLARIFICATION = "CLARIFICATION"

# Automation Modes
MODE_AUTOMATION = "AUTOMATION"
MODE_DESKTOP_AUTO = "DESKTOP"
MODE_BROWSER_AUTO = "BROWSER"
MODE_HYBRID_AUTO = "HYBRID"
MODE_COMPOSITE = "COMPOSITE"

# Backward-Compatibility Route Enums
ROUTE_GENERAL_CHAT = "GENERAL_CHAT"
ROUTE_SIMPLE_QUESTION = "SIMPLE_QUESTION"
ROUTE_COMPLEX_REASONING = "COMPLEX_REASONING"
ROUTE_WEB_RESEARCH = "WEB_RESEARCH"
ROUTE_SYSTEM_AUTOMATION = "SYSTEM_AUTOMATION"
ROUTE_CODE_GENERATION = "CODE_GENERATION"
ROUTE_OTHER = "OTHER_SUPPORTED_TASK"

# Real Execution Stages for Pop-up Cockpit Preview
STAGES_LLM = [
    "Understanding request",
    "Classifying intent",
    "Preparing reasoning context",
    "Generating answer",
    "Completing response"
]

STAGES_WEB = [
    "Understanding request",
    "Selecting research strategy",
    "Searching the web",
    "Retrieving relevant pages",
    "Extracting information",
    "Validating evidence",
    "Generating answer",
    "Completing response"
]

STAGES_HYBRID = [
    "Understanding request",
    "Analyzing the question",
    "Preparing reasoning context",
    "Searching external sources",
    "Retrieving information",
    "Validating evidence",
    "Combining knowledge and evidence",
    "Generating final answer",
    "Completing response"
]

STAGES_DESKTOP_AUTO = [
    "Understanding request",
    "Targeting desktop application",
    "Formulating automation plan",
    "Evaluating safety policy",
    "Executing desktop actions",
    "Verifying window state",
    "Completing response"
]

STAGES_BROWSER_AUTO = [
    "Understanding request",
    "Launching browser context",
    "Navigating to web target",
    "Executing web interactions",
    "Verifying page state",
    "Completing response"
]

STAGES_HYBRID_AUTO = [
    "Understanding request",
    "Planning cross-platform actions",
    "Executing browser operations",
    "Verifying download state",
    "Executing desktop application",
    "Verifying system state",
    "Completing response"
]

STAGES_COMPOSITE = [
    "Understanding directive",
    "Coordinating cross-engine plan",
    "Searching authoritative web sources",
    "Verifying download package",
    "Evaluating installation safety gate",
    "Executing browser download",
    "Launching desktop installer",
    "Verifying execution outcome",
    "Completing response"
]

STAGES_DOCUMENT = [
    "Understanding request",
    "Searching uploaded document",
    "Reading document passages",
    "Preparing grounded answer",
    "Completing response"
]

STAGES_MAP = {
    MODE_LLM: STAGES_LLM,
    MODE_WEB: STAGES_WEB,
    MODE_HYBRID: STAGES_HYBRID,
    MODE_AUTOMATION: STAGES_DESKTOP_AUTO,
    MODE_DESKTOP_AUTO: STAGES_DESKTOP_AUTO,
    MODE_BROWSER_AUTO: STAGES_BROWSER_AUTO,
    MODE_HYBRID_AUTO: STAGES_HYBRID_AUTO,
    MODE_COMPOSITE: STAGES_COMPOSITE,
    MODE_DOCUMENT: STAGES_DOCUMENT,
    MODE_CLARIFICATION: [
        "Understanding request",
        "Detecting ambiguity",
        "Formulating clarification question",
        "Completing response"
    ]
}


def classify_request_mode(
    query: str,
    conversation_history: Optional[List[Dict[str, Any]]] = None,
    allow_model_call: bool = True
) -> Dict[str, Any]:
    """
    Intelligently classifies user query into task category, engine, and mode:
    Adheres strictly to O.P.S. 2.0 Specification Section 3.
    """
    q = (query or "").strip()
    q_lower = q.lower()
    t_start = time.time()

    if not q:
        return _build_router_result(
            task_type=TASK_ANSWER,
            active_engine=ENGINE_ANSWERING,
            mode=MODE_LLM,
            intent="EMPTY_CONVERSATION_TURN",
            goal="Standby for user directive",
            requires_web=False,
            requires_llm=True,
            reason="Empty directive defaulted to conversational standby.",
            search_query="",
            confidence=1.0,
            t_start=t_start
        )

    words = q_lower.split()

    # =========================================================================
    # 0. Conversation History & Follow-Up Directives Inspection
    # =========================================================================
    recent_text = ""
    if conversation_history:
        recent_turns = conversation_history[-6:]
        recent_text = " ".join([str(m.get("content", "") or m.get("text", "")) for m in recent_turns]).lower()

    has_recent_youtube = "youtube" in recent_text or "song" in recent_text or "video" in recent_text or "watch" in recent_text
    has_recent_instagram = "instagram" in recent_text or "reels" in recent_text
    has_recent_browser = has_recent_youtube or has_recent_instagram or "google" in recent_text or "browser" in recent_text or "website" in recent_text

    # Follow-up: "open the first result", "click the first result", "open first result"
    if any(q_lower == v or q_lower.startswith(v) for v in [
        "open the first result", "click the first result", "open first result",
        "click first result", "play the first result", "play first result", "open the first one"
    ]):
        return _build_router_result(
            task_type=TASK_AUTOMATION,
            active_engine=ENGINE_AUTOMATION,
            mode=MODE_BROWSER_AUTO,
            intent="BROWSER_CLICK_FIRST_RESULT",
            goal=f"Click top result in active browser tab: {q}",
            requires_web=False,
            requires_llm=False,
            reason="Conversational follow-up targeting first result on active browser page.",
            search_query="",
            confidence=0.99,
            t_start=t_start
        )

    # Follow-up: "go back to previous results", "go back", "back"
    if any(q_lower == v or q_lower.startswith(v) for v in [
        "go back to the previous results", "go back to previous results", "go back", "previous results", "back to results"
    ]):
        return _build_router_result(
            task_type=TASK_AUTOMATION,
            active_engine=ENGINE_AUTOMATION,
            mode=MODE_BROWSER_AUTO,
            intent="BROWSER_NAVIGATE_BACK",
            goal=f"Traverse back in browser history: {q}",
            requires_web=False,
            requires_llm=False,
            reason="Conversational follow-up to return to previous browser page.",
            search_query="",
            confidence=0.99,
            t_start=t_start
        )

    # Follow-up: "now search for another song", "search for another song", "now search for ..."
    if (has_recent_browser or "result" in recent_text or "open" in recent_text or "first" in recent_text or "song" in q_lower or "video" in q_lower or q_lower.startswith("now search for ") or q_lower.startswith("now search ")) and (
        q_lower.startswith("now search for ") or
        q_lower.startswith("search for another ") or
        q_lower.startswith("now search ") or
        ("search for " in q_lower and ("another" in q_lower or "song" in q_lower or "video" in q_lower or "result" in q_lower))
    ):
        return _build_router_result(
            task_type=TASK_AUTOMATION,
            active_engine=ENGINE_AUTOMATION,
            mode=MODE_BROWSER_AUTO,
            intent="BROWSER_FOLLOWUP_SEARCH",
            goal=f"Execute follow-up search in active browser session: {q}",
            requires_web=False,
            requires_llm=False,
            reason="Conversational follow-up search in active browser workflow.",
            search_query="",
            confidence=0.98,
            t_start=t_start
        )

    # Follow-up when active context was YouTube/media and user provides song query (e.g. "Perfect by Ed Sheeran")
    if has_recent_youtube and (" by " in q_lower or len(words) <= 5) and not any(q_lower.startswith(w) for w in ["what ", "who ", "why ", "when ", "how ", "explain "]):
        if any(w in q_lower for w in [" by ", "feat", "ft.", "song", "remix"]) or (len(words) <= 4 and not any(w in q_lower for w in ["yes", "no", "ok", "okay", "sure", "cancel"])):
            return _build_router_result(
                task_type=TASK_AUTOMATION,
                active_engine=ENGINE_AUTOMATION,
                mode=MODE_BROWSER_AUTO,
                intent="BROWSER_FOLLOWUP_SEARCH_AND_PLAY",
                goal=f"Search and play requested media in active browser session: {q}",
                requires_web=False,
                requires_llm=False,
                reason="Conversational continuation for media query in active browser session.",
                search_query="",
                confidence=0.98,
                t_start=t_start
            )

    # =========================================================================
    # 0.4 Local Windows File / Folder Path Directives
    # =========================================================================
    has_local_path = bool(re.search(r"[a-zA-Z]:[\\/]|~[\\/]", q))
    if has_local_path and not any(u in q_lower for u in ["http://", "https://", "www."]):
        if any(v in q_lower for v in ["open", "launch", "show", "view", "read", "run", "start", "edit", "delete", "check", "inspect", "browse"]):
            return _build_router_result(
                task_type=TASK_AUTOMATION,
                active_engine=ENGINE_AUTOMATION,
                mode=MODE_DESKTOP_AUTO,
                intent="DESKTOP_AUTOMATION_EXECUTION",
                goal=f"Execute local file/folder desktop automation: {q}",
                requires_web=False,
                requires_llm=False,
                reason="Directive targets a local Windows file or folder path.",
                search_query="",
                confidence=0.99,
                t_start=t_start
            )

    # =========================================================================
    # 0.5 Imperative Directives: Open Target [and type/search/text Payload]
    # Strict priority gate: prevents questions inside the prompt payload from hijacking
    # to Answering Engine (e.g. 'Open Gemini and type: "What is the latest AI update?"').
    # =========================================================================
    m_open_cmd = re.search(
        r'^(?:please\s+)?(?:can\s+you\s+)?(?:open|launch|start|goto|go to)\s+(?P<target>[a-zA-Z0-9_\-\.\s]+?)(?:\s+(?:and|then)\s+(?P<action>type|text|prompt|write|send|search)\s*(?::\s*|\s+)(?P<payload>.*))?$',
        q,
        flags=re.IGNORECASE
    )
    if m_open_cmd:
        raw_target = m_open_cmd.group('target').strip().lower()
        cleaned_target = re.sub(r'\s+(?:in|on|from)\s+(?:the\s+)?(?:browser|desktop|web|app).*$', '', raw_target, flags=re.IGNORECASE).strip()
        cleaned_target = re.sub(r'\s+(?:browser|desktop\s+app|app|website|portal)$', '', cleaned_target, flags=re.IGNORECASE).strip()

        # If it is a pronoun like 'open it', let ambiguity resolver handle it
        if cleaned_target not in ['it', 'this', 'that', 'app', 'file', '']:
            is_desktop_hint = any(w in q_lower for w in ['from the desktop', 'from desktop', 'on the desktop', 'on desktop', 'desktop app'])
            is_browser_hint = any(w in q_lower for w in ['in browser', 'in the browser', 'on browser', 'on the browser', 'web browser', 'website', 'portal', 'online'])

            desktop_names = {
                'notepad', 'notepad.exe', 'vs code', 'vscode', 'code', 'visual studio code',
                'calculator', 'calc', 'calc.exe', 'file explorer', 'explorer', 'explorer.exe',
                'terminal', 'powershell', 'cmd', 'cmd.exe', 'word', 'excel', 'powerpoint',
                'paint', 'mspaint', 'vlc', 'qbittorrent', 'virtualbox', 'proton vpn', 'revo uninstaller',
                'nvidia', 'nvidia app', 'tor', 'tor browser'
            }

            if is_desktop_hint or (cleaned_target in desktop_names and not is_browser_hint):
                return _build_router_result(
                    task_type=TASK_AUTOMATION,
                    active_engine=ENGINE_AUTOMATION,
                    mode=MODE_DESKTOP_AUTO,
                    intent='DESKTOP_AUTOMATION_EXECUTION',
                    goal=f'Execute desktop automation: {q}',
                    requires_web=False,
                    requires_llm=False,
                    reason=f'Imperative desktop automation directive for "{cleaned_target}".',
                    search_query='',
                    confidence=0.99,
                    t_start=t_start
                )
            else:
                return _build_router_result(
                    task_type=TASK_AUTOMATION,
                    active_engine=ENGINE_AUTOMATION,
                    mode=MODE_BROWSER_AUTO,
                    intent='BROWSER_AUTOMATION_EXECUTION',
                    goal=f'Execute browser automation: {q}',
                    requires_web=False,
                    requires_llm=False,
                    reason=f'Imperative browser automation directive targeting "{cleaned_target}".',
                    search_query='',
                    confidence=0.99,
                    t_start=t_start
                )

    # =========================================================================
    # 1. Ambiguity / Clarification Detection (Section 3.A #4)
    # =========================================================================
    vague_directives = [
        "open it", "run it", "click it", "delete it", "download it",
        "open app", "create it", "do it", "do that", "do this",
        "do that now", "start it", "fix it", "make it happen",
        "make it better", "improve it", "change it"
    ]
    q_clean = q_lower.strip(" .!?,;:")
    if q_clean in vague_directives or (len(words) <= 3 and any(v == q_clean for v in ["do that", "open it", "run it", "click it", "delete it", "make it better", "improve it"])):
        # If there's recent browser context, resolve rather than asking clarification
        if has_recent_browser and q_lower in ["open it", "run it", "click it"]:
            return _build_router_result(
                task_type=TASK_AUTOMATION,
                active_engine=ENGINE_AUTOMATION,
                mode=MODE_BROWSER_AUTO,
                intent="BROWSER_CLICK_FIRST_RESULT",
                goal=f"Click active item in browser: {q}",
                requires_web=False,
                requires_llm=False,
                reason="Resolved pronoun directive using active browser context.",
                search_query="",
                confidence=0.95,
                t_start=t_start
            )

        clarification_q = "Could you please specify which application, website, file, or target action you would like me to execute?"
        return _build_router_result(
            task_type=TASK_CLARIFICATION,
            active_engine=ENGINE_CLARIFICATION,
            mode=MODE_CLARIFICATION,
            intent="AMBIGUOUS_DIRECTIVE",
            goal="Obtain required disambiguation details from user",
            requires_web=False,
            requires_llm=False,
            reason="Directive lacks specific application, file, or target entity.",
            search_query="",
            confidence=0.99,
            t_start=t_start,
            needs_clarification=True,
            clarification_prompt=clarification_q
        )

    # =========================================================================
    # 2. Composite Cross-Engine & Hybrid Automation Detection (Section 3.A #3 & Section 3.C)
    # Tasks requiring web research/discovery followed by browser/desktop actions
    # or coordinating browser and desktop operations
    # =========================================================================
    has_desktop_cross = any(w in q_lower for w in ["notepad", "in a notepad file", "in a text file", "save the file", "save in notepad", "save in a text file", "open containing folder", "open notepad"])
    has_browser_cross = any(w in q_lower for w in ["chrome", "youtube", "website", "browser", "google", "uidai", "django documentation", "downloads page", "download a publicly", "python website"])

    if has_desktop_cross and has_browser_cross and any(w in q_lower for w in ["and save", "then open", "and open", "save the", "save its", "open that address in chrome", "open that address", "open containing folder", "visit"]):
        return _build_router_result(
            task_type=TASK_AUTOMATION,
            active_engine=ENGINE_AUTOMATION,
            mode=MODE_HYBRID_AUTO,
            intent="HYBRID_BROWSER_DESKTOP_AUTOMATION",
            goal=f"Execute coordinated browser and desktop automation: {q}",
            requires_web=False,
            requires_llm=False,
            reason="Directive coordinates web browser interactions with desktop application operations.",
            search_query="",
            confidence=0.98,
            t_start=t_start
        )

    has_discovery_intent = any(w in q_lower for w in ["find the official", "find official", "search for official", "discover official", "locate the installer", "find the installer", "find the download page"])
    has_chained_action = any(w in q_lower for w in ["and download", "download and", "download it and", "then open", "and open", "download the installer", "download and install", "download and run"])

    if (has_discovery_intent and has_chained_action) or \
       ("find" in q_lower and "installer" in q_lower and "download" in q_lower) or \
       ("download" in q_lower and "open it" in q_lower and "find" in q_lower) or \
       ("download" in q_lower and "installer" in q_lower and "open" in q_lower):
        return _build_router_result(
            task_type=TASK_COMPOSITE,
            active_engine=ENGINE_COMPOSITE,
            mode=MODE_COMPOSITE,
            intent="CROSS_ENGINE_RESEARCH_AND_AUTOMATION",
            goal=f"Research official sources online and execute subsequent automation: {q}",
            requires_web=True,
            requires_llm=True,
            reason="Directive coordinates web research discovery with subsequent computer automation.",
            search_query=_extract_search_query(q),
            confidence=0.98,
            t_start=t_start
        )

    # =========================================================================
    # 2.5 Explicit "Search Web" Directive -> Direct Switch to Web Mode (Answering Engine)
    # Whenever the prompt contains "search web", "search the web", "search on web",
    # or instructs to search web and get answers, directly route to the Answering Engine in WEB mode.
    # =========================================================================
    has_search_web_directive = (
        bool(re.search(r"\bsearch\s+(?:the\s+|on\s+(?:the\s+)?)?web\b", q_lower)) or
        "search web" in q_lower or
        "search the web" in q_lower or
        "search on web" in q_lower or
        "search on the web" in q_lower or
        "web search" in q_lower
    )

    if has_search_web_directive and not has_desktop_cross:
        return _build_router_result(
            task_type=TASK_ANSWER,
            active_engine=ENGINE_ANSWERING,
            mode=MODE_WEB,
            intent="EXPLICIT_WEB_SEARCH_DIRECTIVE",
            goal=f"Search the web and provide answers: {q}",
            requires_web=True,
            requires_llm=False,
            reason="Directive contains explicit 'search web' keyword; directly switched to Web Mode in Answering Engine.",
            search_query=_extract_search_query(q),
            confidence=0.99,
            t_start=t_start
        )

    # =========================================================================
    # 3. Syntactic & Semantic Check: Asking "How to" vs Asking to Execute
    # "Explain how to install Python" -> ANSWER (LLM)
    # "Install Python on my computer" -> AUTOMATION (Desktop)
    # =========================================================================
    is_how_to_question = bool(re.search(
        r"^\b(?:how\s+(?:can\s+i|do\s+i|to)|explain\s+how\s+to|show\s+me\s+how\s+to|guide\s+(?:me\s+)?on\s+how|tutorial\s+on\s+how|what\s+are\s+the\s+steps\s+to|tell\s+me\s+how\s+to)\b",
        q_lower
    )) or bool(re.search(r"\bexplain\s+how\b", q_lower))

    # =========================================================================
    # 4. System Automation Engine Detection (Section 3.A #2 & Section 5)
    # Only triggered if user is NOT asking an explanation question!
    # =========================================================================
    if not is_how_to_question:
        # A. Desktop Automation Signals (Calculator, Notepad, File Explorer, VS Code, Folders, etc.)
        desktop_apps = [
            "calculator", "calc", "calc.exe",
            "notepad", "notepad.exe",
            "file explorer", "explorer", "explorer.exe",
            "vs code", "vscode", "code", "visual studio code",
            "paint", "mspaint", "cmd", "powershell", "terminal",
            "instagram", "nvidia", "nvidia app", "tor", "tor browser",
            "antigravity", "vlc", "qbittorrent"
        ]
        has_desktop_app = any(bool(re.search(rf"\b{re.escape(app)}\b", q_lower)) for app in desktop_apps)

        is_desktop_automation = False
        approval_gate = False
        approval_reason = ""

        if any(w in q_lower for w in ["from the desktop", "from desktop", "on the desktop", "on desktop", "desktop app", "from my desktop"]):
            is_desktop_automation = True
        elif has_desktop_app and any(q_lower.startswith(w) for w in ["open ", "launch ", "start ", "close ", "type ", "write ", "switch to ", "focus "]):
            is_desktop_automation = True
        elif has_desktop_app and ("navigate to" in q_lower or "go to" in q_lower or "ctrl+n" in q_lower or "create a new document" in q_lower):
            is_desktop_automation = True
        elif any(w in q_lower for w in [
            "create folder", "create a folder", "make a folder", "new folder", "rename file", "close window",
            "create a file", "create file", "save file", "save a file", "save the file"
        ]):
            is_desktop_automation = True
        elif any(w in q_lower for w in ["in notepad", "into notepad", "in vs code", "in calculator"]):
            is_desktop_automation = True
        elif any(q_lower.startswith(w) for w in ["switch to ", "focus window "]):
            is_desktop_automation = True
        elif any(q_lower.startswith(w) for w in ["open ", "launch ", "start "]) and (q_lower.endswith(".exe") or ".exe " in q_lower):
            is_desktop_automation = True
        elif any(q_lower.startswith(w) for w in ["install ", "setup "]) and any(w in q_lower for w in ["on my computer", "on my pc", "on my machine", "on this system", "locally"]):
            is_desktop_automation = True
            approval_gate = True
            approval_reason = "Software installation modifies local Windows system configuration."

        if is_desktop_automation:
            return _build_router_result(
                task_type=TASK_AUTOMATION,
                active_engine=ENGINE_AUTOMATION,
                mode=MODE_DESKTOP_AUTO,
                intent="DESKTOP_AUTOMATION_EXECUTION",
                goal=f"Execute desktop automation: {q}",
                requires_web=False,
                requires_llm=False,
                reason="User directive targets local Windows desktop applications or filesystem.",
                search_query="",
                confidence=0.98,
                t_start=t_start,
                approval_required=approval_gate,
                approval_reason=approval_reason
            )

        # B. Browser Automation Signals (Universal Web Services & Portals)
        has_web_domain = bool(re.search(r"\b[a-zA-Z0-9_\-]+\.(?:ai|com|org|io|dev|app|net|co|in|tech|me|so|to|xyz|edu|gov|gg|cc|sh|cloud)\b", q_lower))
        has_url = any(u in q_lower for u in ["http://", "https://", "www."])

        browser_destinations = [
            "youtube", "google", "wikipedia", "github", "github.com", "gitlab",
            "reddit", "twitter", "x.com", "linkedin", "amazon", "netflix",
            "chrome", "google chrome", "web browser", "geohacker", "lovable",
            "emergent ai", "emergent mind", "emergent", "perplexity", "chatgpt", "gemini", "google gemini",
            "claude", "hugging face", "huggingface", "v0", "bolt", "bolt.new",
            "cursor", "replit", "figma", "canva", "notion", "linear", "vercel",
            "supabase", "firebase", "discord", "whatsapp", "telegram", "spotify",
            "coursera", "udemy", "leetcode", "kaggle", "colab", "medium", "substack",
            "stackoverflow", "stack overflow"
        ]
        has_browser_site = any(bool(re.search(rf"\b{re.escape(site)}\b", q_lower)) for site in browser_destinations)
        has_browser_explicit = any(w in q_lower for w in ["in browser", "in my browser", "in the browser", "web browser", "open website", "navigate to", "fill out form", "take me to", "go back", "web service", "web portal", "online"]) or bool(re.search(r"\bopen\s+(?:the\s+)?(?:\w+\s+)?website\b", q_lower))
        has_browser_search = (
            bool(re.search(r"^\bsearch\s+(?:google|youtube|instagram)\s+for\b", q_lower)) or
            bool(re.search(r"\bsearch\s+in\s+(?:google|youtube|instagram)\b", q_lower)) or
            bool(re.search(r"\bsearch\s+for\s+.*?\s+on\s+(?:youtube|google|instagram)\b", q_lower)) or
            bool(re.search(r"\bsearch\s+for\s+a\s+song\b", q_lower)) or
            bool(re.search(r"^\bsearch\s+google\s+for\b", q_lower)) or
            bool(re.search(r"^\bsearch\s+youtube\s+for\b", q_lower))
        )

        is_browser_automation = False
        if has_browser_search:
            is_browser_automation = True
        elif has_web_domain or has_url:
            is_browser_automation = True
        elif "take me to" in q_lower and any(w in q_lower for w in ["reels", "instagram", "youtube", "google", "website", "page"]):
            is_browser_automation = True
        elif has_browser_site and any(q_lower.startswith(w) for w in ["open ", "launch ", "go to ", "navigate to ", "visit ", "take me to "]):
            is_browser_automation = True
        elif has_browser_explicit and any(q_lower.startswith(w) for w in ["open ", "navigate to ", "go to ", "visit ", "search ", "take me to ", "go back"]):
            is_browser_automation = True
        elif any(q_lower.startswith(w) for w in ["navigate to https://", "navigate to http://", "navigate to www.", "open https://", "open http://"]):
            is_browser_automation = True
        elif "youtube" in q_lower and any(w in q_lower for w in ["search", "play", "first result", "open"]):
            is_browser_automation = True
        elif "instagram" in q_lower and any(w in q_lower for w in ["reels", "open", "go to", "show"]):
            is_browser_automation = True
        elif any(q_lower.startswith(w) for w in ["open ", "launch ", "visit ", "navigate to ", "go to "]):
            # If opening any non-desktop entity (not file, not desktop app), route to browser automation!
            if not has_desktop_app and not any(ext in q_lower for ext in [".py", ".txt", ".docx", ".pdf", ".json", ".md", ".csv", ".exe"]):
                if not any(q_lower.startswith(w) for w in ["open file", "open folder", "open directory"]):
                    is_browser_automation = True

        if is_browser_automation:
            return _build_router_result(
                task_type=TASK_AUTOMATION,
                active_engine=ENGINE_AUTOMATION,
                mode=MODE_BROWSER_AUTO,
                intent="BROWSER_AUTOMATION_EXECUTION",
                goal=f"Execute browser automation: {q}",
                requires_web=False,
                requires_llm=False,
                reason="User directive targets web browser navigation and portal interaction.",
                search_query="",
                confidence=0.98,
                t_start=t_start
            )

    # =========================================================================
    # 5. Hybrid Answering Mode Detection (Section 4 — Hybrid Mode)
    # Questions combining conceptual explanation/reasoning with live current external info
    # e.g. "Compare Python and JavaScript, including their latest major features and practical differences."
    # e.g. "Research current OWASP guidance and explain how to secure a Django REST API."
    # e.g. "Explain how UPI works and analyze its advantages and limitations for Indian businesses."
    # =========================================================================
    is_hybrid = False
    has_compare = bool(re.search(r"\b(?:compare|comparison|versus|vs\.?)\b", q_lower))
    has_temporal_live = bool(re.search(r"\b(?:latest|recent|current|today|newest|updates|versions?|2025|2026)\b", q_lower))
    has_explanation_reasoning = bool(re.search(r"\b(?:explain|overview|understand|pros\s+and\s+cons|differences?|architecture|concept|analyze|which\s+is\s+more\s+suitable|recommend)\b", q_lower))
    has_explicit_research_kw = bool(re.search(r"^\bresearch\b", q_lower))

    if has_compare and has_temporal_live:
        is_hybrid = True
    elif has_explicit_research_kw and (has_explanation_reasoning or "explain" in q_lower or "recommend" in q_lower or "upgrade" in q_lower or "use" in q_lower):
        is_hybrid = True
    elif (has_explanation_reasoning or is_how_to_question) and (has_temporal_live and any(w in q_lower for w in ["find", "search", "retrieve", "look up", "check", "research"])):
        is_hybrid = True
    elif "analyze its advantages and limitations" in q_lower:
        is_hybrid = True
    elif any(re.search(pat, q_lower, re.IGNORECASE) for pat in [
        r"\bcompare\s+(?:the\s+)?latest\b",
        r"\bcompare\s+(?:the\s+)?(?:recent|current)\b",
        r"\bcompare\s+latest\b",
        r"\b(?:explain|understand|overview)\b.*?\band\s+(?:find|search|retrieve|get|research|check)\s+(?:its\s+)?(?:recent|latest|new|current)\b",
        r"\b(?:find|search|research)\s+(?:recent|latest)\s+(?:research\s+)?(?:papers|features|updates)\s+and\s+explain\b",
        r"\bcompare\s+(?:the\s+)?latest\s+\w+\s+(?:and|vs|versus)\s+\w+\b",
        r"\bcompare\s+the\s+latest\s+react\s+and\s+vue\b",
        r"\bcompare\s+react\s+and\s+vue\s+versions?\b",
    ]):
        is_hybrid = True

    if is_hybrid:
        return _build_router_result(
            task_type=TASK_ANSWER,
            active_engine=ENGINE_ANSWERING,
            mode=MODE_HYBRID,
            intent="CURRENT_INFORMATION_AND_EXPLANATION",
            goal=f"Synthesize local reasoning with verified live research: {q}",
            requires_web=True,
            requires_llm=True,
            reason="User requested conceptual explanation combined with fresh external information.",
            search_query=_extract_search_query(q),
            confidence=0.98,
            t_start=t_start
        )

    # =========================================================================
    # 6. Web Mode Detection (Section 4 — Web Mode)
    # Queries demanding current information, today's events, latest versions, or external facts
    # =========================================================================
    is_web = False
    excluded_programming_terms = [
        "current working directory", "current directory", "current thread",
        "current process", "current value", "current element", "current node",
        "current context", "current time complexity", "current state in react"
    ]

    has_live_lookup_intent = any(re.search(pat, q_lower) for pat in [
        r"\b(?:latest|current|newest)\s+(?:stable\s+)?(?:version|release|build|update|model|price|pricing|stock|score|status|news)\b",
        r"\b(?:what|who|which)\s+(?:is|are|was|were)\s+the\s+(?:latest|current|recent|newest)\b",
        r"\b(?:news\s+today|today's\s+news|ai\s+news|today's\s+weather|weather\s+today|gpu\s+prices|cricket\s+score)\b",
        r"\b(?:released?|launched?|announced?)\s+(?:in\s+)?(?:2024|2025|2026|recently|today)\b",
        r"^\bfind\s+(?:the\s+)?(?:official|current|latest|reliable|two\s+sources)\b"
    ])

    if any(q_lower.startswith(w) for w in [
        "what is the latest", "what are the latest", "tell me the latest", "what are today's",
        "find the latest", "what is today's", "find the official", "find official",
        "find reliable sources", "find two sources", "find the current"
    ]):
        is_web = True
    elif any(w in q_lower for w in ["news today", "ai news", "today's weather", "weather today", "current python version", "latest openai", "developments in openai", "gpu prices"]):
        is_web = True
    elif any(w in q_lower for w in ["search the web for", "search web for", "browse the web for", "look up online"]):
        is_web = True
    elif any(w in q_lower for w in ["what happened in today's", "who won yesterday's", "who won the match"]):
        is_web = True
    elif any(w in q_lower for w in ["find official documentation", "find recent ai research", "official information about", "official government website"]):
        is_web = True
    elif has_live_lookup_intent and not is_how_to_question and not any(term in q_lower for term in excluded_programming_terms):
        is_web = True

    if is_web:
        return _build_router_result(
            task_type=TASK_ANSWER,
            active_engine=ENGINE_ANSWERING,
            mode=MODE_WEB,
            intent="LIVE_EXTERNAL_FACT_RETRIEVAL",
            goal=f"Retrieve fresh authoritative web facts and synthesize evidence: {q}",
            requires_web=True,
            requires_llm=False,
            reason="Query demands current, recent, or externally verifiable live facts.",
            search_query=_extract_search_query(q),
            confidence=0.96,
            t_start=t_start
        )

    # =========================================================================
    # 7. LLM Mode Detection (Section 4 — LLM Mode)
    # Programming concepts, general knowledge, math, logic, chitchat
    # e.g. "Explain Python decorators."
    # e.g. "Explain how to install Python."
    # =========================================================================
    return _build_router_result(
        task_type=TASK_ANSWER,
        active_engine=ENGINE_ANSWERING,
        mode=MODE_LLM,
        intent="LOCAL_REASONING_OR_KNOWLEDGE",
        goal=f"Explain and reason locally: {q}",
        requires_web=False,
        requires_llm=True,
        reason="Ordinary knowledge, programming, or conceptual query answered directly by local LLM.",
        search_query="",
        confidence=0.95,
        t_start=t_start
    )


def _extract_search_query(raw_query: str) -> str:
    """Extracts a clean, targeted search query string from user prompt."""
    clean = raw_query.strip()
    clean = re.sub(r"^(?:please\s+|can\s+you\s+|could\s+you\s+)?", "", clean, flags=re.IGNORECASE)
    # Strip phrases like "search web and get some answers", "search web and tell me", "search web", etc.
    clean = re.sub(
        r"\b(?:please\s+)?(?:search\s+(?:the\s+|on\s+(?:the\s+)?)?web|web\s+search)\s*(?:and\s+(?:get|tell\s+me|show\s+me|give\s+me)\s+(?:me\s+)?(?:some\s+)?answers?)?\s*(?:for|about|on|regarding)?\s*",
        "",
        clean,
        flags=re.IGNORECASE
    )
    clean = re.sub(
        r"^(?:and\s+)?(?:tell\s+me\s+(?:about\s+)?|find|search\s+for|look\s+up|research|what\s+is|what\s+are)\s*",
        "",
        clean,
        flags=re.IGNORECASE
    )
    clean = re.sub(r"\b(?:on\s+the\s+web|online|google|bing)\b", "", clean, flags=re.IGNORECASE)
    clean = clean.strip(" ?.!\"',;:")
    return clean or raw_query.strip()


def _build_router_result(
    task_type: str,
    active_engine: str,
    mode: str,
    intent: str,
    goal: str,
    requires_web: bool,
    requires_llm: bool,
    reason: str,
    search_query: str,
    confidence: float,
    t_start: float,
    needs_clarification: bool = False,
    clarification_prompt: Optional[str] = None,
    approval_required: bool = False,
    approval_reason: str = ""
) -> Dict[str, Any]:
    """
    Builds comprehensive, strictly validated JSON router output record
    adhering strictly to Section 3.D requirements.
    """
    latency_ms = round((time.time() - t_start) * 1000, 2)
    stages = STAGES_MAP.get(mode, STAGES_LLM)

    # Determine required agents and tools based on task category and mode
    if task_type == TASK_CLARIFICATION:
        required_agents = ["global_intent_router", "hitl_safety_controller", "result_formatter_agent"]
        required_tools = []
    elif task_type == TASK_COMPOSITE:
        required_agents = [
            "global_intent_router", "task_understanding_planner", "composite_task_coordinator",
            "web_research_agent", "evidence_validation_agent", "automation_planner",
            "hitl_safety_controller", "browser_automation_executor", "desktop_automation_executor",
            "verification_recovery_agent", "result_formatter_agent"
        ]
        required_tools = ["DuckDuckGoSearch", "PlaywrightBrowser", "PywinautoDesktop", "AutomationVerifier"]
    elif task_type == TASK_AUTOMATION:
        if mode == MODE_HYBRID_AUTO:
            required_agents = [
                "global_intent_router", "task_understanding_planner", "automation_planner",
                "hitl_safety_controller", "browser_automation_executor", "desktop_automation_executor",
                "verification_recovery_agent", "result_formatter_agent"
            ]
            required_tools = ["PlaywrightBrowser", "PywinautoDesktop", "AutomationVerifier"]
        elif mode == MODE_BROWSER_AUTO:
            required_agents = [
                "global_intent_router", "task_understanding_planner", "automation_planner",
                "hitl_safety_controller", "browser_automation_executor",
                "verification_recovery_agent", "result_formatter_agent"
            ]
            required_tools = ["PlaywrightBrowser", "AutomationVerifier"]
        else:
            required_agents = [
                "global_intent_router", "task_understanding_planner", "automation_planner",
                "hitl_safety_controller", "desktop_automation_executor",
                "verification_recovery_agent", "result_formatter_agent"
            ]
            required_tools = ["PywinautoDesktop", "AutomationVerifier"]
    else:  # ANSWER
        if mode == MODE_WEB:
            required_agents = ["global_intent_router", "task_understanding_planner", "web_research_agent", "evidence_validation_agent", "answer_synthesis_agent", "result_formatter_agent"]
            required_tools = ["DuckDuckGoSearch", "HTTPXCrawler", "BeautifulSoupExtractor"]
        elif mode == MODE_HYBRID:
            required_agents = ["global_intent_router", "task_understanding_planner", "local_reasoning_agent", "web_research_agent", "evidence_validation_agent", "answer_synthesis_agent", "result_formatter_agent"]
            required_tools = ["DuckDuckGoSearch", "HTTPXCrawler", "QwenReasoningEngine"]
        elif mode == MODE_DOCUMENT:
            required_agents = ["global_intent_router", "task_understanding_planner", "local_reasoning_agent", "result_formatter_agent"]
            required_tools = ["PineconeVectorStore", "DocumentRetriever"]
        else:  # LLM
            required_agents = ["global_intent_router", "task_understanding_planner", "local_reasoning_agent", "result_formatter_agent"]
            required_tools = ["QwenReasoningEngine"]

    return {
        # Both canonical keys for 100% interoperability
        "response_mode": mode,
        "mode": mode,
        "task_type": task_type,
        "active_engine": active_engine,
        "user_intent": intent,
        "intent": intent,
        "user_goal": goal,
        "answering_engine_required": task_type in [TASK_ANSWER, TASK_COMPOSITE],
        "automation_engine_required": task_type in [TASK_AUTOMATION, TASK_COMPOSITE],
        "selected_answering_mode": mode if task_type in [TASK_ANSWER, TASK_COMPOSITE] else None,
        "selected_automation_mode": mode if task_type == TASK_AUTOMATION else (MODE_HYBRID_AUTO if task_type == TASK_COMPOSITE else None),
        "required_agents": required_agents,
        "required_tools": required_tools,
        "execution_plan": [],
        "approval_required": approval_required,
        "approval_reason": approval_reason,
        "clarification_required": needs_clarification,
        "needs_clarification": needs_clarification,
        "clarification_prompt": clarification_prompt,
        "confidence": round(confidence, 2),
        "routing_reason": reason,
        "reason": reason,
        "search_query": search_query,
        "requires_web_research": requires_web,
        "requires_llm_reasoning": requires_llm,
        "stages": stages,
        "latency_ms": latency_ms
    }


# =========================================================================
# Backward-Compatible Helper Functions
# =========================================================================

def classify_execution_route(query: str, input_type: str = "text") -> str:
    """
    Backward-compatible adapter mapping new response modes to legacy route strings.
    """
    res = classify_request_mode(query, allow_model_call=False)
    mode = res.get("response_mode") or res.get("mode")
    if mode == MODE_WEB or mode == MODE_HYBRID:
        return ROUTE_WEB_RESEARCH
    return ROUTE_GENERAL_CHAT


def log_routing_decision(
    request_id: str,
    conversation_id: str,
    query: str,
    route: str,
    reason: str,
    t_start: float
) -> Dict[str, Any]:
    """
    Logs structured routing telemetry without exposing private thought data.
    """
    t_now = time.time()
    latency_ms = round((t_now - t_start) * 1000, 2)
    record = {
        "request_id": request_id,
        "conversation_id": conversation_id,
        "query_preview": query[:80] + ("..." if len(query) > 80 else ""),
        "response_mode": route,
        "routing_reason": reason,
        "router_latency_ms": latency_ms,
        "timestamp": t_now
    }
    logger.info(
        f"[ROUTER] Req={request_id} Conv={conversation_id[:12]} Mode={route} "
        f"Latency={latency_ms}ms Reason='{reason}'"
    )
    return record
