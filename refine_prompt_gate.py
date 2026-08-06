r"""refine_prompt_gate.py - desktop pre-agent gate for refine_prompt.py.

Flow: paste/type raw prompt -> choose a configured target -> refine -> review/edit
brief -> confirm copies the clarified/compressed brief to the clipboard so you can
paste it into Cursor / Claude / Antigravity.

Primary purpose: avoid miscommunication that wastes cloud tokens (clear English,
translate VI/KO, preserve paths/code/ids verbatim; caveman brief format).
Secondary: show Caveman skill + CBM MCP readiness and offer Install/fix.

This file is the canonical desktop UI entry point for the standalone tool.

Usage:
    python refine_prompt_gate.py
    python refine_prompt_gate.py --raw "..."
    .\\RefinePromptGate.ps1
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import queue
import sys
import threading
import time
import tkinter as tk
from dataclasses import dataclass
from tkinter import messagebox, ttk
import urllib.error
import urllib.request

_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if _SCRIPT_DIR not in sys.path:
    sys.path.insert(0, _SCRIPT_DIR)

from userconfig import CONFIG  # noqa: E402
from refine_prompt import (  # noqa: E402
    AGENT_STACK_INSTALL_GUIDE,
    DEFAULT_MODEL,
    SYSTEM_PROMPT,
    agent_defaults_configured,
    detect_agent_stack,
    format_agent_stack_status,
    install_agent_stack,
    prepare_refine_user_message,
    refine_prompt,
    run_agent_stack_install,
)

_LOGGER = logging.getLogger("scripts")
_LOG_FORMAT = logging.Formatter("%(asctime)s - %(levelname)s - %(message)s")

_PROVIDER_PRESETS = {
    "Gemini": {
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai",
        "api_key_env": "GEMINI_API_KEY",
        "model": "gemini-2.5-flash-lite",
    },
    "Groq": {
        "base_url": "https://api.groq.com/openai/v1",
        "api_key_env": "GROQ_API_KEY",
        "model": "llama-3.3-70b-versatile",
    },
    "OpenRouter": {
        "base_url": "https://openrouter.ai/api/v1",
        "api_key_env": "OPENROUTER_API_KEY",
        "model": "meta-llama/llama-3.3-70b-instruct:free",
    },
    "DeepSeek": {
        "base_url": "https://api.deepseek.com",
        "api_key_env": "DEEPSEEK_API_KEY",
        "model": "deepseek-chat",
    },
    "Custom": {
        "base_url": "",
        "api_key_env": "LLM_API_KEY",
        "model": "",
    },
}

_EMPTY_SELECTION_TEXT = "Install Ollama or configure a cloud API"
_TEXTBOX_MIN_LINES = 1
_TEXTBOX_MAX_LINES = 5

_UI_LANGUAGE_OPTIONS = {
    "English": "en",
    "Tiếng Việt": "vi",
    "한국어": "ko",
}

_UI_TEXT = {
    "en": {
        "title": "Refine Prompt Gate - Clarity first",
        "intro": "Write in English, Vietnamese, or Korean. Refined output is always English.",
        "ui_language": "UI language",
        "agent_stack": "Agent stack (Caveman + CBM)",
        "ready_suffix": "ready",
        "action_suffix": "action needed",
        "install_fix": "Install / fix",
        "refresh_status": "Refresh status",
        "show_guide": "Show install guide",
        "ok_state": "OK",
        "missing_state": "MISSING",
        "missing_stack": "Missing: {items}. {hint}",
        "install_hint": "Use Install / fix when the setup helper is available.",
        "manual_hint": "Setup helper not found; open the install guide for manual steps.",
        "install_guide_title": "Install guide - Caveman + CBM",
        "setup_missing_title": "Setup helper missing",
        "setup_missing_msg": "install_agent_stack.ps1 / setup_pc.ps1 was not found next to this script.",
        "rerun_install_title": "Re-run install?",
        "rerun_install_msg": "Caveman and CBM already look ready.\n\nRun install/fix again?",
        "install_stack_title": "Install agent stack",
        "install_stack_msg": "Install/fix Caveman and codebase-memory-mcp now?\n\n{status}",
        "installing_stack": "Installing agent stack (CBM + Caveman)...",
        "install_finished_status": "Agent stack install finished",
        "install_incomplete_status": "Agent stack install incomplete",
        "install_ok_title": "Install complete",
        "install_ok_msg": "Caveman skill and CBM MCP were detected.",
        "install_incomplete_title": "Install incomplete",
        "install_incomplete_msg": "Installation finished but Caveman/CBM is still not detected.",
        "stack_incomplete_title": "Agent stack incomplete",
        "stack_incomplete_msg": "Caveman and/or CBM MCP was not fully detected:\n\n{status}\n\nYes = install/fix, then refine\nNo = refine anyway\nCancel = abort",
        "installing_before_refine": "Installing agent stack before refinement...",
        "setup_incomplete_status": "Setup incomplete - refinement cancelled",
        "setup_incomplete_title": "Setup incomplete",
        "setup_incomplete_msg": "{error}\n\nRefine anyway?",
        "setup_default_error": "Installation did not finish configuring the agent stack.",
        "scan_project": "Scan project (CBM)",
        "scan_hint": "(default ON - fail soft; always reads AGENTS.md / handoff)",
        "selection": "Selection",
        "cloud_settings": "Cloud Settings",
        "model": "Model",
        "request_builder": "Request builder",
        "builder_hint": "Describe the request in order. Evidence and correction are optional.",
        "goal": "1. Goal: What should the AI deliver?",
        "problem": "2. Problem: What is happening now?",
        "evidence": "3. Evidence: Logs / debug / stack trace (optional)",
        "correction": "4. Correction: What should improve? (optional)",
        "refine": "Refine",
        "cancel_refine": "Cancel refine",
        "paste_goal": "Paste goal from clipboard",
        "clear": "Clear",
        "progress": "Progress",
        "ready": "Ready",
        "log": "Log",
        "refined_brief": "Refined brief in English (editable)",
        "confirm_copy": "Confirm -> Copy to clipboard",
        "copy_only": "Copy only",
        "close": "Close",
        "initial_status": "Fill goal, problem, evidence, correction. Ctrl+Enter = Refine | Ctrl+S = Confirm",
        "empty_selection": "Install Ollama or configure a cloud API",
        "selected": "Selected: {name} ({state})",
        "active": "active",
        "inactive": "inactive",
        "api_key_missing": "inactive: API key missing",
        "cancel_requested": "Cancel requested",
        "clipboard_empty": "Clipboard is empty or does not contain text",
        "pasted_goal": "Pasted goal prompt ({count} chars)",
        "cleared": "Cleared",
        "no_prompt_title": "No prompt",
        "no_prompt_msg": "Fill Goal, Problem, Evidence, or Correction first.",
        "no_target_title": "No target",
        "nothing_copy_title": "Nothing to copy",
        "nothing_copy_msg": "Refine first, or edit the brief.",
        "nothing_confirm_title": "Nothing to confirm",
        "nothing_confirm_msg": "Refine a prompt first.",
        "refine_first_title": "Refine first",
        "refine_first_msg": "Output is empty. Click Refine, review the brief, then Confirm.",
        "copied_title": "Copied",
        "copied_msg": "The English refined prompt is on the clipboard.\n\nPaste it into your coding agent chat and send.",
        "copied_status": "Copied ({count} chars) - paste into your agent",
        "confirmed_status": "Confirmed and copied ({count} chars) - paste into your coding agent",
        "refine_cancelled": "Refine cancelled",
        "refine_error": "Refine failed; no English output was produced: {error}",
        "refining_with": "Refining with {target}",
        "enriching": "Enriching prompt (project scan / CBM / log)...",
        "review_ready": "Ready - review/edit the English brief, then Confirm ({count} chars)",
        "cloud_title": "Cloud Settings",
        "cloud_hint": "Select a cloud service and model, then enter its API key for this session.",
        "provider": "Provider",
        "service_name": "Service name",
        "base_url": "Base URL",
        "api_key_env": "API key environment variable",
        "api_key": "API key",
        "save": "Save",
        "cancel": "Cancel",
        "missing_name_title": "Missing name",
        "missing_name_msg": "Enter a cloud service name.",
        "missing_url_title": "Missing URL",
        "missing_url_msg": "Enter a base URL for the cloud service.",
        "missing_model_title": "Missing model",
        "missing_model_msg": "Enter a model name.",
    },
    "vi": {
        "title": "Cổng Tinh Chỉnh Prompt - Ưu tiên rõ ràng",
        "intro": "Nhập bằng tiếng Anh, Việt hoặc Hàn. Kết quả tinh chỉnh luôn bằng tiếng Anh.",
        "ui_language": "Ngôn ngữ giao diện",
        "agent_stack": "Bộ công cụ agent (Caveman + CBM)",
        "ready_suffix": "sẵn sàng",
        "action_suffix": "cần xử lý",
        "install_fix": "Cài đặt / sửa",
        "refresh_status": "Làm mới trạng thái",
        "show_guide": "Xem hướng dẫn cài đặt",
        "ok_state": "OK",
        "missing_state": "THIẾU",
        "missing_stack": "Thiếu: {items}. {hint}",
        "install_hint": "Dùng Cài đặt / sửa khi có công cụ thiết lập.",
        "manual_hint": "Không tìm thấy công cụ thiết lập; mở hướng dẫn để cài thủ công.",
        "install_guide_title": "Hướng dẫn cài đặt - Caveman + CBM",
        "setup_missing_title": "Thiếu công cụ thiết lập",
        "setup_missing_msg": "Không tìm thấy install_agent_stack.ps1 / setup_pc.ps1 cạnh script này.",
        "rerun_install_title": "Cài đặt lại?",
        "rerun_install_msg": "Caveman và CBM đã sẵn sàng.\n\nVẫn chạy cài đặt/sửa lại?",
        "install_stack_title": "Cài bộ công cụ agent",
        "install_stack_msg": "Cài đặt/sửa Caveman và codebase-memory-mcp ngay?\n\n{status}",
        "installing_stack": "Đang cài bộ công cụ agent (CBM + Caveman)...",
        "install_finished_status": "Đã cài xong bộ công cụ agent",
        "install_incomplete_status": "Cài bộ công cụ agent chưa hoàn tất",
        "install_ok_title": "Cài đặt hoàn tất",
        "install_ok_msg": "Đã phát hiện Caveman skill và CBM MCP.",
        "install_incomplete_title": "Cài đặt chưa hoàn tất",
        "install_incomplete_msg": "Đã cài xong nhưng vẫn chưa phát hiện Caveman/CBM.",
        "stack_incomplete_title": "Bộ công cụ agent chưa đầy đủ",
        "stack_incomplete_msg": "Chưa phát hiện đầy đủ Caveman và/hoặc CBM MCP:\n\n{status}\n\nYes = cài/sửa rồi tinh chỉnh\nNo = vẫn tinh chỉnh\nCancel = hủy",
        "installing_before_refine": "Đang cài bộ công cụ agent trước khi tinh chỉnh...",
        "setup_incomplete_status": "Thiết lập chưa hoàn tất - đã hủy tinh chỉnh",
        "setup_incomplete_title": "Thiết lập chưa hoàn tất",
        "setup_incomplete_msg": "{error}\n\nVẫn tinh chỉnh?",
        "setup_default_error": "Quá trình cài đặt chưa cấu hình xong bộ công cụ agent.",
        "scan_project": "Quét dự án (CBM)",
        "scan_hint": "(mặc định BẬT - nếu lỗi vẫn tiếp tục; luôn đọc AGENTS.md / handoff)",
        "selection": "Lựa chọn",
        "cloud_settings": "Cài đặt cloud",
        "model": "Mô hình",
        "request_builder": "Nội dung yêu cầu",
        "builder_hint": "Mô tả theo thứ tự. Bằng chứng và yêu cầu sửa là tùy chọn.",
        "goal": "1. Mục tiêu: AI cần tạo ra kết quả gì?",
        "problem": "2. Vấn đề: Hiện tại đang xảy ra điều gì?",
        "evidence": "3. Bằng chứng: Log / debug / stack trace (tùy chọn)",
        "correction": "4. Điều chỉnh: Kết quả cần cải thiện gì? (tùy chọn)",
        "refine": "Tinh chỉnh",
        "cancel_refine": "Hủy tinh chỉnh",
        "paste_goal": "Dán mục tiêu từ clipboard",
        "clear": "Xóa",
        "progress": "Tiến trình",
        "ready": "Sẵn sàng",
        "log": "Nhật ký",
        "refined_brief": "Prompt tiếng Anh đã tinh chỉnh (có thể sửa)",
        "confirm_copy": "Xác nhận -> Sao chép",
        "copy_only": "Chỉ sao chép",
        "close": "Đóng",
        "initial_status": "Điền mục tiêu, vấn đề, bằng chứng, điều chỉnh. Ctrl+Enter = Tinh chỉnh | Ctrl+S = Xác nhận",
        "empty_selection": "Cài Ollama hoặc cấu hình API cloud",
        "selected": "Đã chọn: {name} ({state})",
        "active": "đang hoạt động",
        "inactive": "không hoạt động",
        "api_key_missing": "không hoạt động: thiếu API key",
        "cancel_requested": "Đã yêu cầu hủy",
        "clipboard_empty": "Clipboard trống hoặc không chứa văn bản",
        "pasted_goal": "Đã dán mục tiêu ({count} ký tự)",
        "cleared": "Đã xóa",
        "no_prompt_title": "Chưa có nội dung",
        "no_prompt_msg": "Hãy điền Mục tiêu, Vấn đề, Bằng chứng hoặc Điều chỉnh.",
        "no_target_title": "Chưa có mô hình",
        "nothing_copy_title": "Không có gì để sao chép",
        "nothing_copy_msg": "Hãy tinh chỉnh trước hoặc sửa prompt kết quả.",
        "nothing_confirm_title": "Không có gì để xác nhận",
        "nothing_confirm_msg": "Hãy tinh chỉnh prompt trước.",
        "refine_first_title": "Cần tinh chỉnh trước",
        "refine_first_msg": "Kết quả đang trống. Nhấn Tinh chỉnh, xem lại rồi Xác nhận.",
        "copied_title": "Đã sao chép",
        "copied_msg": "Prompt tiếng Anh đã được sao chép.\n\nHãy dán vào khung chat của coding agent và gửi.",
        "copied_status": "Đã sao chép ({count} ký tự) - hãy dán vào agent",
        "confirmed_status": "Đã xác nhận và sao chép ({count} ký tự) - hãy dán vào coding agent",
        "refine_cancelled": "Đã hủy tinh chỉnh",
        "refine_error": "Tinh chỉnh thất bại; không tạo kết quả tiếng Anh: {error}",
        "refining_with": "Đang tinh chỉnh bằng {target}",
        "enriching": "Đang bổ sung ngữ cảnh (quét dự án / CBM / log)...",
        "review_ready": "Sẵn sàng - xem/sửa prompt tiếng Anh rồi Xác nhận ({count} ký tự)",
        "cloud_title": "Cài đặt cloud",
        "cloud_hint": "Chọn dịch vụ cloud và mô hình, sau đó nhập API key cho phiên này.",
        "provider": "Nhà cung cấp",
        "service_name": "Tên dịch vụ",
        "base_url": "URL cơ sở",
        "api_key_env": "Biến môi trường API key",
        "api_key": "API key",
        "save": "Lưu",
        "cancel": "Hủy",
        "missing_name_title": "Thiếu tên",
        "missing_name_msg": "Hãy nhập tên dịch vụ cloud.",
        "missing_url_title": "Thiếu URL",
        "missing_url_msg": "Hãy nhập URL cơ sở của dịch vụ cloud.",
        "missing_model_title": "Thiếu mô hình",
        "missing_model_msg": "Hãy nhập tên mô hình.",
    },
    "ko": {
        "title": "프롬프트 정제 도구 - 명확성 우선",
        "intro": "영어, 베트남어 또는 한국어로 입력하세요. 정제 결과는 항상 영어입니다.",
        "ui_language": "UI 언어",
        "agent_stack": "에이전트 스택 (Caveman + CBM)",
        "ready_suffix": "준비됨",
        "action_suffix": "조치 필요",
        "install_fix": "설치 / 복구",
        "refresh_status": "상태 새로고침",
        "show_guide": "설치 안내 보기",
        "ok_state": "정상",
        "missing_state": "누락",
        "missing_stack": "누락: {items}. {hint}",
        "install_hint": "설정 도구가 있으면 설치 / 복구를 사용하세요.",
        "manual_hint": "설정 도구가 없습니다. 수동 설치 안내를 여세요.",
        "install_guide_title": "설치 안내 - Caveman + CBM",
        "setup_missing_title": "설정 도구 없음",
        "setup_missing_msg": "이 스크립트 옆에서 install_agent_stack.ps1 / setup_pc.ps1을 찾지 못했습니다.",
        "rerun_install_title": "다시 설치할까요?",
        "rerun_install_msg": "Caveman과 CBM이 이미 준비되었습니다.\n\n설치/복구를 다시 실행할까요?",
        "install_stack_title": "에이전트 스택 설치",
        "install_stack_msg": "Caveman과 codebase-memory-mcp를 지금 설치/복구할까요?\n\n{status}",
        "installing_stack": "에이전트 스택 설치 중 (CBM + Caveman)...",
        "install_finished_status": "에이전트 스택 설치 완료",
        "install_incomplete_status": "에이전트 스택 설치 미완료",
        "install_ok_title": "설치 완료",
        "install_ok_msg": "Caveman 스킬과 CBM MCP가 감지되었습니다.",
        "install_incomplete_title": "설치 미완료",
        "install_incomplete_msg": "설치가 끝났지만 Caveman/CBM이 아직 감지되지 않습니다.",
        "stack_incomplete_title": "에이전트 스택 미완료",
        "stack_incomplete_msg": "Caveman 또는 CBM MCP가 완전히 감지되지 않았습니다:\n\n{status}\n\nYes = 설치/복구 후 정제\nNo = 그대로 정제\nCancel = 중단",
        "installing_before_refine": "정제 전에 에이전트 스택 설치 중...",
        "setup_incomplete_status": "설정 미완료 - 정제 취소됨",
        "setup_incomplete_title": "설정 미완료",
        "setup_incomplete_msg": "{error}\n\n그래도 정제할까요?",
        "setup_default_error": "설치 과정에서 에이전트 스택 구성이 완료되지 않았습니다.",
        "scan_project": "프로젝트 스캔 (CBM)",
        "scan_hint": "(기본 켜짐 - 실패해도 계속; AGENTS.md / handoff는 항상 읽음)",
        "selection": "선택",
        "cloud_settings": "클라우드 설정",
        "model": "모델",
        "request_builder": "요청 작성",
        "builder_hint": "순서대로 설명하세요. 증거와 수정 요청은 선택 사항입니다.",
        "goal": "1. 목표: AI가 무엇을 제공해야 하나요?",
        "problem": "2. 문제: 현재 어떤 일이 발생하나요?",
        "evidence": "3. 증거: 로그 / 디버그 / 스택 트레이스 (선택)",
        "correction": "4. 수정: 무엇을 개선해야 하나요? (선택)",
        "refine": "정제",
        "cancel_refine": "정제 취소",
        "paste_goal": "클립보드에서 목표 붙여넣기",
        "clear": "지우기",
        "progress": "진행 상황",
        "ready": "준비됨",
        "log": "로그",
        "refined_brief": "정제된 영어 프롬프트 (편집 가능)",
        "confirm_copy": "확인 -> 클립보드 복사",
        "copy_only": "복사만",
        "close": "닫기",
        "initial_status": "목표, 문제, 증거, 수정 내용을 입력하세요. Ctrl+Enter = 정제 | Ctrl+S = 확인",
        "empty_selection": "Ollama를 설치하거나 클라우드 API를 설정하세요",
        "selected": "선택됨: {name} ({state})",
        "active": "활성",
        "inactive": "비활성",
        "api_key_missing": "비활성: API key 없음",
        "cancel_requested": "취소 요청됨",
        "clipboard_empty": "클립보드가 비어 있거나 텍스트가 없습니다",
        "pasted_goal": "목표 프롬프트를 붙여넣음 ({count}자)",
        "cleared": "지움",
        "no_prompt_title": "프롬프트 없음",
        "no_prompt_msg": "목표, 문제, 증거 또는 수정 내용을 먼저 입력하세요.",
        "no_target_title": "대상 없음",
        "nothing_copy_title": "복사할 내용 없음",
        "nothing_copy_msg": "먼저 정제하거나 결과 프롬프트를 편집하세요.",
        "nothing_confirm_title": "확인할 내용 없음",
        "nothing_confirm_msg": "먼저 프롬프트를 정제하세요.",
        "refine_first_title": "먼저 정제하세요",
        "refine_first_msg": "결과가 비어 있습니다. 정제를 누르고 검토한 다음 확인하세요.",
        "copied_title": "복사됨",
        "copied_msg": "정제된 영어 프롬프트가 클립보드에 복사되었습니다.\n\n코딩 에이전트 채팅에 붙여넣고 전송하세요.",
        "copied_status": "복사됨 ({count}자) - 에이전트에 붙여넣으세요",
        "confirmed_status": "확인 및 복사됨 ({count}자) - 코딩 에이전트에 붙여넣으세요",
        "refine_cancelled": "정제 취소됨",
        "refine_error": "정제 실패; 영어 결과가 생성되지 않았습니다: {error}",
        "refining_with": "{target}(으)로 정제 중",
        "enriching": "프롬프트에 컨텍스트 추가 중 (프로젝트 스캔 / CBM / 로그)...",
        "review_ready": "준비됨 - 영어 프롬프트를 검토/편집한 뒤 확인하세요 ({count}자)",
        "cloud_title": "클라우드 설정",
        "cloud_hint": "클라우드 서비스와 모델을 선택한 뒤 이 세션의 API key를 입력하세요.",
        "provider": "제공자",
        "service_name": "서비스 이름",
        "base_url": "기본 URL",
        "api_key_env": "API key 환경 변수",
        "api_key": "API key",
        "save": "저장",
        "cancel": "취소",
        "missing_name_title": "이름 없음",
        "missing_name_msg": "클라우드 서비스 이름을 입력하세요.",
        "missing_url_title": "URL 없음",
        "missing_url_msg": "클라우드 서비스의 기본 URL을 입력하세요.",
        "missing_model_title": "모델 없음",
        "missing_model_msg": "모델 이름을 입력하세요.",
    },
}


def _ui_text(language: str, key: str, **values) -> str:
    catalog = _UI_TEXT.get(language, _UI_TEXT["en"])
    template = catalog.get(key, _UI_TEXT["en"].get(key, key))
    return template.format(**values)


@dataclass
class PromptTarget:
    key: str
    kind: str
    name: str
    model: str
    base_url: str = ""
    api_key_env: str = ""
    timeout_sec: int = 0
    temperature: float = 0.2
    max_tokens: int = 2048
    active: bool = False
    note: str = ""

    def label(self) -> str:
        state = "active" if self.active else (self.note or "inactive")
        return f"{self.name} | {self.model or 'unset'} | {state}"


def _default_ollama_model() -> str:
    return CONFIG.get("ollama", {}).get("llm_model") or DEFAULT_MODEL


def _derive_service_name(base_url: str, fallback: str = "Custom") -> str:
    url = (base_url or "").lower()
    if "generativelanguage.googleapis.com" in url:
        return "Gemini"
    if "api.groq.com" in url:
        return "Groq"
    if "openrouter.ai" in url:
        return "OpenRouter"
    if "api.deepseek.com" in url:
        return "DeepSeek"
    return fallback


def _service_active(service: dict) -> bool:
    base_url = (service.get("base_url") or "").strip()
    model = (service.get("model") or "").strip()
    api_key_env = (service.get("api_key_env") or "").strip()
    if not base_url or not model or not api_key_env:
        return False
    return bool(os.environ.get(api_key_env, "").strip())


def _normalize_cloud_service(service: dict) -> dict:
    base_url = (service.get("base_url") or "").strip()
    model = (service.get("model") or "").strip()
    api_key_env = (service.get("api_key_env") or "LLM_API_KEY").strip()
    name = (service.get("name") or "").strip() or _derive_service_name(base_url)
    timeout_sec = int(service.get("timeout_sec") or 120)
    temperature = float(service.get("temperature") or 0.2)
    max_tokens = int(service.get("max_tokens") or 2048)
    return {
        "kind": "cloud",
        "name": name,
        "model": model,
        "base_url": base_url,
        "api_key_env": api_key_env,
        "timeout_sec": timeout_sec,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "active": _service_active(
            {
                "base_url": base_url,
                "model": model,
                "api_key_env": api_key_env,
            }
        ),
    }


def _cloud_services_from_config() -> list[dict]:
    services: list[dict] = []
    raw_services = CONFIG.get("cloud_services", [])
    if isinstance(raw_services, dict):
        raw_services = list(raw_services.values())
    if isinstance(raw_services, list):
        for item in raw_services:
            if isinstance(item, dict):
                services.append(_normalize_cloud_service(item))

    legacy_cloud = CONFIG.get("cloud", {})
    if isinstance(legacy_cloud, dict):
        legacy = _normalize_cloud_service(legacy_cloud)
        if legacy["base_url"] or legacy["model"]:
            services.append(legacy)

    unique: list[dict] = []
    seen: set[tuple[str, str, str]] = set()
    for service in services:
        key = (
            service.get("name", ""),
            service.get("base_url", ""),
            service.get("model", ""),
        )
        if key in seen:
            continue
        seen.add(key)
        unique.append(service)
    return unique


def _local_target() -> PromptTarget | None:
    model = _default_ollama_model().strip()
    url = (CONFIG.get("ollama", {}).get("generate_url") or "").strip()
    if not model or not url:
        return None
    active = bool(model and url)
    return PromptTarget(
        key=f"ollama:{model}",
        kind="ollama",
        name="Ollama",
        model=model,
        active=active,
        note="active" if active else "inactive",
    )


def _target_from_cloud_service(service: dict) -> PromptTarget:
    active = _service_active(service)
    note = "active" if active else "inactive: api key missing"
    return PromptTarget(
        key=f"cloud:{service.get('name', '')}:{service.get('base_url', '')}:{service.get('model', '')}",
        kind="cloud",
        name=service.get("name", "Cloud"),
        model=service.get("model", ""),
        base_url=service.get("base_url", ""),
        api_key_env=service.get("api_key_env", ""),
        timeout_sec=int(service.get("timeout_sec") or 120),
        temperature=float(service.get("temperature") or 0.2),
        max_tokens=int(service.get("max_tokens") or 2048),
        active=active,
        note=note,
    )


def wrap_brief(brief: str) -> str:
    """Same stdout contract as refine_prompt.py main() — agent stack (Caveman/CBM)
    lives in the environment, not as injected directive text."""
    return brief.strip()


class QueueLogHandler(logging.Handler):
    def __init__(self, event_queue: queue.Queue):
        super().__init__()
        self.event_queue = event_queue
        self.setFormatter(_LOG_FORMAT)

    def emit(self, record: logging.LogRecord) -> None:
        try:
            self.event_queue.put(("log", self.format(record)))
        except Exception:
            pass



def _close_response_quietly(response) -> None:
    try:
        if response is not None:
            response.close()
    except Exception:
        pass


class CloudSettingsPopup(tk.Toplevel):
    def __init__(
        self,
        master: tk.Misc,
        initial_service: dict | None,
        on_save,
        language: str = "en",
    ) -> None:
        super().__init__(master)
        self._language = language if language in _UI_TEXT else "en"
        self.title(_ui_text(self._language, "cloud_title"))
        self.geometry("760x420")
        self.minsize(680, 360)
        self.transient(master)
        self.grab_set()

        self._on_save = on_save
        self._service = initial_service or {}

        root = ttk.Frame(self, padding=12)
        root.pack(fill=tk.BOTH, expand=True)

        ttk.Label(
            root,
            text=_ui_text(self._language, "cloud_hint"),
        ).pack(anchor=tk.W, pady=(0, 10))

        form = ttk.Frame(root)
        form.pack(fill=tk.BOTH, expand=True)
        form.columnconfigure(1, weight=1)

        self.provider_var = tk.StringVar()
        self.name_var = tk.StringVar()
        self.base_url_var = tk.StringVar()
        self.model_var = tk.StringVar()
        self.api_key_env_var = tk.StringVar()
        self.api_key_var = tk.StringVar()

        ttk.Label(form, text=_ui_text(self._language, "provider")).grid(
            row=0, column=0, sticky=tk.W, pady=4
        )
        self.provider_combo = ttk.Combobox(
            form,
            state="readonly",
            values=list(_PROVIDER_PRESETS.keys()),
            textvariable=self.provider_var,
        )
        self.provider_combo.grid(row=0, column=1, sticky=tk.EW, pady=4)
        self.provider_combo.bind("<<ComboboxSelected>>", self.on_provider_selected)

        ttk.Label(form, text=_ui_text(self._language, "service_name")).grid(
            row=1, column=0, sticky=tk.W, pady=4
        )
        ttk.Entry(form, textvariable=self.name_var).grid(
            row=1, column=1, sticky=tk.EW, pady=4
        )

        ttk.Label(form, text=_ui_text(self._language, "model")).grid(
            row=2, column=0, sticky=tk.W, pady=4
        )
        ttk.Entry(form, textvariable=self.model_var).grid(
            row=2, column=1, sticky=tk.EW, pady=4
        )

        ttk.Label(form, text=_ui_text(self._language, "base_url")).grid(
            row=3, column=0, sticky=tk.W, pady=4
        )
        ttk.Entry(form, textvariable=self.base_url_var).grid(
            row=3, column=1, sticky=tk.EW, pady=4
        )

        ttk.Label(form, text=_ui_text(self._language, "api_key_env")).grid(
            row=4, column=0, sticky=tk.W, pady=4
        )
        ttk.Entry(form, textvariable=self.api_key_env_var).grid(
            row=4, column=1, sticky=tk.EW, pady=4
        )

        ttk.Label(form, text=_ui_text(self._language, "api_key")).grid(
            row=5, column=0, sticky=tk.W, pady=4
        )
        ttk.Entry(form, textvariable=self.api_key_var, show="*").grid(
            row=5, column=1, sticky=tk.EW, pady=4
        )

        button_row = ttk.Frame(root)
        button_row.pack(fill=tk.X, pady=(12, 0))
        ttk.Button(
            button_row,
            text=_ui_text(self._language, "save"),
            command=self.on_save,
        ).pack(side=tk.RIGHT)
        ttk.Button(
            button_row,
            text=_ui_text(self._language, "cancel"),
            command=self.destroy,
        ).pack(side=tk.RIGHT, padx=6)

        self._seed_fields()
        self.protocol("WM_DELETE_WINDOW", self.destroy)

    def _seed_fields(self) -> None:
        service = self._service
        base_url = (service.get("base_url") or "").strip()
        provider = _derive_service_name(base_url)
        self.provider_var.set(provider if provider in _PROVIDER_PRESETS else "Custom")
        preset = _PROVIDER_PRESETS.get(self.provider_var.get(), _PROVIDER_PRESETS["Custom"])
        self.name_var.set(service.get("name", provider or "Custom"))
        self.base_url_var.set(base_url or preset["base_url"])
        self.model_var.set(service.get("model", preset["model"]))
        self.api_key_env_var.set(service.get("api_key_env", preset["api_key_env"]))

    def on_provider_selected(self, _event: tk.Event | None = None) -> None:
        preset = _PROVIDER_PRESETS.get(self.provider_var.get(), _PROVIDER_PRESETS["Custom"])
        if preset["base_url"]:
            self.base_url_var.set(preset["base_url"])
        if preset["model"]:
            self.model_var.set(preset["model"])
        if preset["api_key_env"]:
            self.api_key_env_var.set(preset["api_key_env"])
        if self.provider_var.get() != "Custom":
            self.name_var.set(self.provider_var.get())

    def on_save(self) -> None:
        name = self.name_var.get().strip()
        base_url = self.base_url_var.get().strip()
        model = self.model_var.get().strip()
        api_key_env = self.api_key_env_var.get().strip() or "LLM_API_KEY"
        api_key = self.api_key_var.get().strip()

        if not name:
            messagebox.showwarning(
                _ui_text(self._language, "missing_name_title"),
                _ui_text(self._language, "missing_name_msg"),
            )
            return
        if not base_url:
            messagebox.showwarning(
                _ui_text(self._language, "missing_url_title"),
                _ui_text(self._language, "missing_url_msg"),
            )
            return
        if not model:
            messagebox.showwarning(
                _ui_text(self._language, "missing_model_title"),
                _ui_text(self._language, "missing_model_msg"),
            )
            return

        if api_key:
            os.environ[api_key_env] = api_key

        service = {
            "kind": "cloud",
            "name": name,
            "model": model,
            "base_url": base_url,
            "api_key_env": api_key_env,
            "timeout_sec": 120,
            "temperature": 0.2,
            "max_tokens": 2048,
        }
        self._on_save(service)
        self.destroy()


class PromptGateApp(tk.Tk):
    def __init__(self, model: str, backend: str = "auto") -> None:
        super().__init__()
        # Provisional size; _fit_initial_geometry() sets final size from content.
        self.geometry("1100x700")
        self.minsize(800, 560)

        self._busy = False
        self._cancel_requested = False
        self._cancel_event: threading.Event | None = None
        self._active_response = None
        self._event_queue: queue.Queue = queue.Queue()
        self._log_handler: QueueLogHandler | None = None
        self._cloud_services = _cloud_services_from_config()
        self._targets: list[PromptTarget] = []
        self._target_map: dict[str, PromptTarget] = {}
        self._selected_target_key = ""
        self._default_model = model
        self._backend_filter = (backend or "auto").strip().lower()
        self._ui_language = "en"
        self._localized_widgets: dict[str, tk.Widget] = {}

        def localized(widget: tk.Widget, key: str) -> tk.Widget:
            self._localized_widgets[key] = widget
            widget.configure(text=_ui_text(self._ui_language, key))
            return widget

        root = ttk.Frame(self, padding=12)
        root.pack(fill=tk.BOTH, expand=True)

        header = ttk.Frame(root)
        header.pack(fill=tk.X, pady=(0, 8))
        localized(ttk.Label(header), "intro").pack(side=tk.LEFT)

        language_controls = ttk.Frame(header)
        language_controls.pack(side=tk.RIGHT)
        localized(ttk.Label(language_controls), "ui_language").pack(side=tk.LEFT)
        self.ui_language_var = tk.StringVar(value="English")
        self.language_combo = ttk.Combobox(
            language_controls,
            state="readonly",
            textvariable=self.ui_language_var,
            values=list(_UI_LANGUAGE_OPTIONS.keys()),
            width=12,
        )
        self.language_combo.pack(side=tk.LEFT, padx=(6, 0))
        self.language_combo.bind("<<ComboboxSelected>>", self._on_ui_language_selected)

        self.stack_frame = ttk.LabelFrame(root)
        self.stack_frame.pack(fill=tk.X, pady=(0, 8))
        stack_inner = ttk.Frame(self.stack_frame, padding=8)
        stack_inner.pack(fill=tk.X)

        self.caveman_status_var = tk.StringVar(value="Caveman: ...")
        self.cbm_status_var = tk.StringVar(value="CBM MCP: ...")
        ttk.Label(stack_inner, textvariable=self.caveman_status_var).pack(anchor=tk.W)
        ttk.Label(stack_inner, textvariable=self.cbm_status_var).pack(anchor=tk.W)

        stack_btns = ttk.Frame(stack_inner)
        stack_btns.pack(fill=tk.X, pady=(6, 0))
        self.install_stack_btn = localized(
            ttk.Button(stack_btns, command=self.on_install_agent_stack),
            "install_fix",
        )
        self.install_stack_btn.pack(side=tk.LEFT)
        self.refresh_stack_btn = localized(
            ttk.Button(stack_btns, command=self._refresh_agent_stack),
            "refresh_status",
        )
        self.refresh_stack_btn.pack(side=tk.LEFT, padx=6)
        self.show_guide_btn = localized(
            ttk.Button(stack_btns, command=self.on_show_install_guide),
            "show_guide",
        )
        self.show_guide_btn.pack(side=tk.LEFT)

        self.stack_guide_var = tk.StringVar(value="")
        self.stack_guide_label = ttk.Label(
            stack_inner, textvariable=self.stack_guide_var, wraplength=980
        )
        self.stack_guide_label.pack(anchor=tk.W, pady=(6, 0))

        enrich = ttk.Frame(root)
        enrich.pack(fill=tk.X, pady=(0, 8))
        self.scan_cbm_var = tk.BooleanVar(value=True)
        self.scan_cbm_check = localized(
            ttk.Checkbutton(enrich, variable=self.scan_cbm_var),
            "scan_project",
        )
        self.scan_cbm_check.pack(side=tk.LEFT)
        localized(ttk.Label(enrich), "scan_hint").pack(side=tk.LEFT, padx=(12, 0))

        selector = ttk.Frame(root)
        selector.pack(fill=tk.X, pady=(0, 8))

        localized(ttk.Label(selector), "selection").pack(side=tk.LEFT)
        self.target_var = tk.StringVar()
        self.target_combo = ttk.Combobox(
            selector,
            state="readonly",
            textvariable=self.target_var,
            width=68,
            values=[],
        )
        self.target_combo.pack(side=tk.LEFT, padx=(8, 8))
        self.target_combo.bind("<<ComboboxSelected>>", self.on_target_selected)

        self.cloud_settings_btn = localized(
            ttk.Button(selector, command=self.on_cloud_settings),
            "cloud_settings",
        )
        self.cloud_settings_btn.pack(side=tk.LEFT, padx=(0, 8))

        self.selection_notice_var = tk.StringVar(value="")
        ttk.Label(selector, textvariable=self.selection_notice_var).pack(side=tk.LEFT)

        model_row = ttk.Frame(root)
        model_row.pack(fill=tk.X, pady=(0, 8))
        localized(ttk.Label(model_row), "model").pack(side=tk.LEFT)
        self.model_var = tk.StringVar(value=self._default_model)
        self.model_entry = ttk.Entry(model_row, textvariable=self.model_var, width=42)
        self.model_entry.pack(side=tk.LEFT, padx=(8, 0))

        builder = localized(ttk.LabelFrame(root), "request_builder")
        builder.pack(fill=tk.X, pady=(0, 8))
        localized(ttk.Label(builder), "builder_hint").grid(
            row=0, column=0, columnspan=2, sticky=tk.W, padx=8, pady=(6, 4)
        )
        builder.columnconfigure(0, weight=1, uniform="request_field")
        builder.columnconfigure(1, weight=1, uniform="request_field")

        def add_field(label_key: str, attr: str, row: int, column: int) -> None:
            field = ttk.Frame(builder)
            field.grid(row=row, column=column, sticky=tk.NSEW, padx=8, pady=(0, 6))
            localized(ttk.Label(field), label_key).pack(anchor=tk.W)
            text_frame = ttk.Frame(field)
            text_frame.pack(fill=tk.BOTH, expand=True)
            text = tk.Text(text_frame, height=1, wrap=tk.WORD, undo=True)
            text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
            scroll = ttk.Scrollbar(text_frame, orient=tk.VERTICAL, command=text.yview)
            scroll.pack(side=tk.RIGHT, fill=tk.Y)
            text.configure(yscrollcommand=scroll.set)
            self._bind_textbox_autosize(text)
            setattr(self, attr, text)

        add_field("goal", "raw", 1, 0)
        add_field("problem", "problem", 1, 1)
        add_field("evidence", "error_log", 2, 0)
        add_field("correction", "correction", 2, 1)

        button_row = ttk.Frame(root)
        button_row.pack(fill=tk.X, pady=(0, 10))
        self.refine_btn = localized(
            ttk.Button(button_row, command=self.on_refine),
            "refine",
        )
        self.refine_btn.pack(side=tk.LEFT)
        self.cancel_btn = localized(
            ttk.Button(button_row, command=self.on_cancel_refine),
            "cancel_refine",
        )
        self.cancel_btn.pack(side=tk.LEFT, padx=6)
        self.paste_btn = localized(
            ttk.Button(button_row, command=self.on_paste_raw),
            "paste_goal",
        )
        self.paste_btn.pack(side=tk.LEFT, padx=6)
        self.clear_btn = localized(
            ttk.Button(button_row, command=self.on_clear),
            "clear",
        )
        self.clear_btn.pack(side=tk.LEFT)

        progress = localized(ttk.LabelFrame(root), "progress")
        progress.pack(fill=tk.X, expand=False, pady=(0, 8))

        progress_top = ttk.Frame(progress, padding=10)
        progress_top.pack(fill=tk.X)
        self.progress_status_var = tk.StringVar(value=self._t("ready"))
        ttk.Label(progress_top, textvariable=self.progress_status_var).pack(anchor=tk.W)
        self.progress_bar = ttk.Progressbar(progress_top, mode="indeterminate")
        self.progress_bar.pack(fill=tk.X, pady=(6, 8))

        localized(ttk.Label(progress_top), "log").pack(anchor=tk.W)
        self.log_text = tk.Text(progress_top, height=3, wrap=tk.WORD, state=tk.DISABLED)
        self.log_text.pack(fill=tk.X, expand=False)

        localized(ttk.Label(root), "refined_brief").pack(anchor=tk.W)
        out_frame = ttk.Frame(root)
        out_frame.pack(fill=tk.X, expand=False, pady=(0, 8))
        self.out = tk.Text(out_frame, height=_TEXTBOX_MIN_LINES, wrap=tk.WORD, undo=True)
        self.out.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        out_scroll = ttk.Scrollbar(out_frame, orient=tk.VERTICAL, command=self.out.yview)
        out_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self.out.configure(yscrollcommand=out_scroll.set)
        self._bind_textbox_autosize(self.out)

        bottom = ttk.Frame(root)
        bottom.pack(fill=tk.X)
        self.confirm_btn = localized(
            ttk.Button(bottom, command=self.on_confirm),
            "confirm_copy",
        )
        self.confirm_btn.pack(side=tk.LEFT)
        self.copy_btn = localized(
            ttk.Button(bottom, command=self.on_copy_only),
            "copy_only",
        )
        self.copy_btn.pack(side=tk.LEFT, padx=6)
        self.close_btn = localized(
            ttk.Button(bottom, command=self.destroy),
            "close",
        )
        self.close_btn.pack(side=tk.RIGHT)

        self.status = tk.StringVar(value=self._t("initial_status"))
        ttk.Label(root, textvariable=self.status).pack(anchor=tk.W, pady=(6, 0))

        self._apply_ui_language(refresh_dynamic=False)
        self._refresh_agent_stack()
        self._refresh_targets()
        self._fit_initial_geometry()
        self.raw.focus_set()
        self.protocol("WM_DELETE_WINDOW", self.destroy)
        self.bind("<Control-Return>", lambda _e: self.on_refine())
        self.bind("<Control-s>", lambda _e: self.on_confirm())
        self.after(100, self._drain_events)

    def _fit_initial_geometry(self) -> None:
        """Fit the packed UI to the available desktop without hiding actions."""
        self.update_idletasks()
        req_w = max(1100, int(self.winfo_reqwidth()))
        req_h = int(self.winfo_reqheight())
        screen_w = max(800, int(self.winfo_screenwidth()))
        screen_h = max(560, int(self.winfo_screenheight()))
        max_w = max(800, int(screen_w * 0.95))
        max_h = max(560, int(screen_h * 0.90))
        width = min(req_w, max_w)
        height = min(max(req_h, 560), max_h)
        self.geometry(f"{width}x{height}")
        self.minsize(800, min(req_h, max_h))

    def _t(self, key: str, **values) -> str:
        return _ui_text(self._ui_language, key, **values)

    def _target_label(self, target: PromptTarget) -> str:
        if target.active:
            state = self._t("active")
        elif "api key missing" in (target.note or "").lower():
            state = self._t("api_key_missing")
        else:
            state = self._t("inactive")
        return f"{target.name} | {target.model or '-'} | {state}"

    def _selected_notice(self, target: PromptTarget) -> str:
        state = self._t("active") if target.active else self._t("inactive")
        return self._t("selected", name=target.name, state=state)

    def _apply_ui_language(self, *, refresh_dynamic: bool = True) -> None:
        self.title(self._t("title"))
        for key, widget in self._localized_widgets.items():
            widget.configure(text=self._t(key))
        if not refresh_dynamic:
            return
        self.status.set(self._t("initial_status"))
        self.progress_status_var.set(self._t("ready"))
        self._refresh_agent_stack()
        self._refresh_targets(keep_key=self._selected_target_key)
        self._fit_initial_geometry()

    def _on_ui_language_selected(self, _event: tk.Event | None = None) -> None:
        language = _UI_LANGUAGE_OPTIONS.get(self.ui_language_var.get(), "en")
        if language == self._ui_language:
            return
        self._ui_language = language
        self._apply_ui_language()

    def _textbox_target_height(self, textbox: tk.Text) -> int:
        content_lines = int(textbox.index("end-1c").split(".")[0])
        return max(_TEXTBOX_MIN_LINES, min(_TEXTBOX_MAX_LINES, content_lines))

    def _autosize_textbox(self, textbox: tk.Text) -> None:
        new_height = self._textbox_target_height(textbox)
        if int(textbox.cget("height")) == new_height:
            return
        textbox.configure(height=new_height)

    def _bind_textbox_autosize(self, textbox: tk.Text) -> None:
        textbox.edit_modified(False)

        def _on_modified(_event: tk.Event | None = None, box: tk.Text = textbox) -> None:
            if not box.edit_modified():
                return
            box.edit_modified(False)
            self._autosize_textbox(box)

        textbox.bind("<<Modified>>", _on_modified, add="+")
        self.after_idle(lambda: self._autosize_textbox(textbox))

    def _append_log(self, text: str) -> None:
        self.log_text.configure(state=tk.NORMAL)
        self.log_text.insert(tk.END, text + "\n")
        self.log_text.see(tk.END)
        self.log_text.configure(state=tk.DISABLED)

    def _widget_text(self, widget: tk.Text) -> str:
        return widget.get("1.0", tk.END).strip()

    def _build_request_text(self) -> str:
        parts: list[str] = []
        goal = self._widget_text(self.raw)
        problem = self._widget_text(self.problem)
        correction = self._widget_text(self.correction)
        if goal:
            parts.append("TASK / EXPECTED RESULT:\n" + goal)
        if problem:
            parts.append("CURRENT PROBLEM:\n" + problem)
        if correction:
            parts.append("CORRECTION / IMPROVED OUTPUT WANTED:\n" + correction)
        return "\n\n".join(parts).strip()

    def _refresh_agent_stack(self) -> None:
        status = detect_agent_stack()
        cav = status["caveman"]
        cbm = status["cbm"]
        cav_state = self._t("ok_state") if cav["ok"] else self._t("missing_state")
        cbm_state = self._t("ok_state") if cbm["ok"] else self._t("missing_state")
        self.caveman_status_var.set(f"Caveman: {cav_state} - {cav['detail']}")
        self.cbm_status_var.set(f"CBM MCP: {cbm_state} - {cbm['detail']}")
        # Never leave install-guide text in the UI when stack is OK (buttons + label + var).
        self.stack_guide_var.set("")
        if status["ok"]:
            self.stack_frame.configure(
                text=f"{self._t('agent_stack')} - {self._t('ready_suffix')}"
            )
            self.install_stack_btn.pack_forget()
            self.show_guide_btn.pack_forget()
            self.stack_guide_label.pack_forget()
        else:
            self.stack_frame.configure(
                text=f"{self._t('agent_stack')} - {self._t('action_suffix')}"
            )
            missing = []
            if not cav["ok"]:
                missing.append("Caveman skill")
            if not cbm["ok"]:
                missing.append("CBM MCP")
            hint = self._t("install_hint")
            if not status["setup_available"]:
                hint = self._t("manual_hint")
            # Short hint only - never dump AGENT_STACK_INSTALL_GUIDE into the panel.
            self.stack_guide_var.set(
                self._t("missing_stack", items=", ".join(missing), hint=hint)
            )
            if not self.install_stack_btn.winfo_ismapped():
                self.install_stack_btn.pack(side=tk.LEFT, before=self.refresh_stack_btn)
            if not self.show_guide_btn.winfo_ismapped():
                self.show_guide_btn.pack(side=tk.LEFT, after=self.refresh_stack_btn)
            if not self.stack_guide_label.winfo_ismapped():
                self.stack_guide_label.pack(anchor=tk.W, pady=(6, 0))
            self.install_stack_btn.configure(
                state=tk.NORMAL if status["setup_available"] else tk.DISABLED
            )

    def on_show_install_guide(self) -> None:
        messagebox.showinfo(self._t("install_guide_title"), AGENT_STACK_INSTALL_GUIDE)

    def on_install_agent_stack(self) -> None:
        if self._busy:
            return
        status = detect_agent_stack()
        if not status["setup_available"]:
            messagebox.showwarning(
                self._t("setup_missing_title"),
                self._t("setup_missing_msg") + "\n\n" + AGENT_STACK_INSTALL_GUIDE,
            )
            return
        if status["ok"]:
            if not messagebox.askyesno(
                self._t("rerun_install_title"),
                self._t("rerun_install_msg"),
            ):
                return
        elif not messagebox.askyesno(
            self._t("install_stack_title"),
            self._t("install_stack_msg", status=format_agent_stack_status(status)),
        ):
            return

        self._set_busy(True, self._t("installing_stack"))

        def worker() -> None:
            try:
                result = run_agent_stack_install()
                ok = agent_defaults_configured()
                msg = None if ok else (
                    f"Install finished (exit {result.returncode}) but detection still incomplete.\n\n"
                    + format_agent_stack_status()
                )
            except Exception as e:
                ok, msg = False, str(e)
            self.after(0, lambda: self._on_install_stack_done(ok, msg))

        threading.Thread(target=worker, daemon=True).start()

    def _on_install_stack_done(self, ok: bool, msg: str | None) -> None:
        self._refresh_agent_stack()
        status_key = "install_finished_status" if ok else "install_incomplete_status"
        self._set_busy(False, self._t(status_key))
        if ok:
            messagebox.showinfo(
                self._t("install_ok_title"),
                self._t("install_ok_msg"),
            )
        else:
            messagebox.showerror(
                self._t("install_incomplete_title"),
                (msg or self._t("install_incomplete_msg"))
                + "\n\n"
                + AGENT_STACK_INSTALL_GUIDE,
            )

    def _refresh_targets(self, keep_key: str | None = None) -> None:
        self._targets = []
        self._target_map = {}

        local_target = _local_target()
        if local_target:
            self._targets.append(local_target)

        for service in self._cloud_services:
            target = _target_from_cloud_service(service)
            self._targets.append(target)

        self._targets = [t for t in self._targets if t.model or t.kind == "ollama"]
        if self._backend_filter == "none":
            self._targets = []
        elif self._backend_filter == "ollama":
            self._targets = [t for t in self._targets if t.kind == "ollama"]
        elif self._backend_filter == "cloud":
            self._targets = [t for t in self._targets if t.kind == "cloud"]
        self._target_map = {t.key: t for t in self._targets}

        labels = [self._target_label(t) for t in self._targets]
        self.target_combo.configure(values=labels)

        if not self._targets:
            self.target_var.set("")
            self._selected_target_key = ""
            empty_text = self._t("empty_selection")
            self.selection_notice_var.set(empty_text)
            self.refine_btn.configure(state=tk.DISABLED)
            self.progress_status_var.set(empty_text)
            self.status.set(empty_text)
            self.model_var.set("")
            return

        selected_key = keep_key or self._selected_target_key
        if selected_key not in self._target_map:
            selected_key = self._targets[0].key
        self._selected_target_key = selected_key
        target = self._target_map[selected_key]
        self.target_var.set(self._target_label(target))
        self.selection_notice_var.set(self._selected_notice(target))
        self.refine_btn.configure(state=tk.NORMAL)
        if not self._busy:
            self.progress_status_var.set(self._selected_notice(target))
        if target.model:
            self.model_var.set(target.model)

    def _selected_target(self) -> PromptTarget | None:
        return self._target_map.get(self._selected_target_key)

    def on_target_selected(self, _event: tk.Event | None = None) -> None:
        label = self.target_var.get()
        for target in self._targets:
            if self._target_label(target) == label:
                self._selected_target_key = target.key
                if target.model:
                    self.model_var.set(target.model)
                self.selection_notice_var.set(self._selected_notice(target))
                self.progress_status_var.set(self._selected_notice(target))
                break

    def on_cancel_refine(self) -> None:
        if not self._busy:
            return
        self._cancel_requested = True
        if self._cancel_event is not None:
            self._cancel_event.set()
        self._close_active_response()
        self.progress_status_var.set(self._t("cancel_requested"))
        self.status.set(self._t("cancel_requested"))
        self.out.delete("1.0", tk.END)

    def _close_active_response(self) -> None:
        response = self._active_response
        self._active_response = None
        _close_response_quietly(response)

    def on_cloud_settings(self) -> None:
        selected = self._selected_target()
        service = None
        if selected and selected.kind == "cloud":
            service = {
                "name": selected.name,
                "model": selected.model,
                "base_url": selected.base_url,
                "api_key_env": selected.api_key_env,
                "timeout_sec": selected.timeout_sec,
                "temperature": selected.temperature,
                "max_tokens": selected.max_tokens,
            }
        elif self._cloud_services:
            service = self._cloud_services[0]

        CloudSettingsPopup(
            self,
            service,
            self._on_cloud_service_saved,
            language=self._ui_language,
        )

    def _on_cloud_service_saved(self, service: dict) -> None:
        updated: list[dict] = []
        replaced = False
        for existing in self._cloud_services:
            if existing.get("name", "").lower() == service.get("name", "").lower():
                updated.append(service)
                replaced = True
            else:
                updated.append(existing)
        if not replaced:
            updated.append(service)
        self._cloud_services = updated
        self._refresh_targets(
            keep_key=f"cloud:{service.get('name', '')}:{service.get('base_url', '')}:{service.get('model', '')}"
        )

    def _set_busy(self, busy: bool, msg: str | None = None) -> None:
        self._busy = busy
        state = tk.DISABLED if busy else tk.NORMAL
        self.refine_btn.configure(state=state if self._targets else tk.DISABLED)
        self.cancel_btn.configure(state=tk.NORMAL if busy else tk.DISABLED)
        self.confirm_btn.configure(state=state)
        self.model_entry.configure(state=state)
        self.target_combo.configure(state="disabled" if busy or not self._targets else "readonly")
        self.cloud_settings_btn.configure(state=state)
        self.language_combo.configure(state="disabled" if busy else "readonly")
        status = detect_agent_stack()
        if status["ok"]:
            self.install_stack_btn.configure(state=tk.DISABLED)
        else:
            self.install_stack_btn.configure(
                state=tk.DISABLED if busy or not status["setup_available"] else tk.NORMAL
            )
        if busy:
            self.progress_bar.start(12)
        else:
            self.progress_bar.stop()
        if msg is not None:
            self.progress_status_var.set(msg)
            self.status.set(msg)

    def _install_log_handler(self) -> None:
        if self._log_handler is not None:
            return
        self._log_handler = QueueLogHandler(self._event_queue)
        _LOGGER.addHandler(self._log_handler)

    def _remove_log_handler(self) -> None:
        if self._log_handler is None:
            return
        _LOGGER.removeHandler(self._log_handler)
        self._log_handler = None

    def _queue_event(self, kind: str, value: str) -> None:
        self._event_queue.put((kind, value))

    def on_paste_raw(self) -> None:
        try:
            text = self.clipboard_get()
        except tk.TclError:
            self.status.set(self._t("clipboard_empty"))
            return
        self.raw.delete("1.0", tk.END)
        self.problem.delete("1.0", tk.END)
        self.error_log.delete("1.0", tk.END)
        self.correction.delete("1.0", tk.END)
        self.raw.insert("1.0", text)
        self.status.set(self._t("pasted_goal", count=len(text)))

    def on_clear(self) -> None:
        self.raw.delete("1.0", tk.END)
        self.error_log.delete("1.0", tk.END)
        self.out.delete("1.0", tk.END)
        self.log_text.configure(state=tk.NORMAL)
        self.log_text.delete("1.0", tk.END)
        self.log_text.configure(state=tk.DISABLED)
        self.progress_status_var.set(self._t("ready"))
        self.status.set(self._t("cleared"))

    def _enrichment_kwargs(self) -> dict:
        # Gate always scans project agent context (AGENTS.md / handoff / sessions index).
        # CBM is optional but defaults ON; empty Error/Debug/Log box is omitted.
        return {
            "scan_cbm": bool(self.scan_cbm_var.get()),
            "include_agent_context": True,
            "agent_context_extra": "",
            "log_text": self.error_log.get("1.0", tk.END).strip(),
        }

    def _parse_cloud_chunk(self, line: str) -> tuple[str, bool]:
        line = line.strip()
        if not line:
            return "", False
        if line.startswith("data:"):
            line = line[5:].strip()
        if not line:
            return "", False
        if line == "[DONE]":
            return "", True
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            return "", False

        choices = obj.get("choices") or []
        if not choices:
            return obj.get("response", "") or "", bool(obj.get("done"))

        choice0 = choices[0] or {}
        delta = choice0.get("delta") or {}
        message = choice0.get("message") or {}
        text = delta.get("content") or message.get("content") or obj.get("response", "") or ""
        done = bool(obj.get("done")) or bool(choice0.get("finish_reason"))
        return text, done

    def _refine_cloud(
        self,
        raw: str,
        target: PromptTarget,
        cancel_event: threading.Event | None = None,
        *,
        enrich: dict | None = None,
    ) -> str:
        base_url = (target.base_url or "").rstrip("/")
        model = (target.model or "").strip()
        timeout = int(target.timeout_sec or 120)
        api_key_env = (target.api_key_env or "LLM_API_KEY").strip()
        api_key = os.environ.get(api_key_env, "").strip()

        if not base_url or not model:
            _LOGGER.warning("cloud target missing base_url or model")
            self._queue_event("status", "cloud target missing base_url or model")
            return raw
        if not api_key:
            _LOGGER.warning("cloud api key missing in env %s", api_key_env)
            self._queue_event("status", f"cloud api key missing in env {api_key_env}")
            return raw

        user_message = prepare_refine_user_message(raw, **(enrich or {}))
        url = base_url + "/chat/completions"
        payload = {
            "model": model,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_message},
            ],
            "temperature": target.temperature,
            "max_tokens": target.max_tokens,
            "stream": True,
        }
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=data,
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {api_key}"},
        )

        _LOGGER.info(
            "[refine_prompt] cloud target=%s model=%s endpoint=%s timeout=%ss",
            target.name,
            model,
            url,
            timeout,
        )
        self._queue_event("status", f"{target.name} | {model}")

        start = time.monotonic()
        stop = threading.Event()
        parts: list[str] = []
        state = {"first": False, "chars": 0, "chunks": 0}

        def cancel_watcher() -> None:
            while not stop.wait(0.1):
                if cancel_event is None or not cancel_event.is_set():
                    continue
                self._close_active_response()
                return

        def heartbeat() -> None:
            while not stop.wait(4):
                if cancel_event is not None and cancel_event.is_set():
                    return
                elapsed = int(time.monotonic() - start)
                if state["first"]:
                    self._queue_event(
                        "status",
                        f"{target.name}: streaming {state['chars']} chars / {state['chunks']} chunks, {elapsed}s elapsed",
                    )
                else:
                    self._queue_event(
                        "status",
                        f"{target.name}: waiting for first token, {elapsed}s elapsed",
                    )

        threading.Thread(target=heartbeat, daemon=True).start()
        if cancel_event is not None:
            threading.Thread(target=cancel_watcher, daemon=True).start()

        try:
            with urllib.request.urlopen(req, timeout=timeout) as response:
                self._active_response = response
                for raw_line in response:
                    if cancel_event is not None and cancel_event.is_set():
                        self._queue_event("status", f"{target.name}: cancel requested")
                        return raw
                    line = raw_line.decode("utf-8", "ignore").strip()
                    tok, done = self._parse_cloud_chunk(line)
                    if tok:
                        if not state["first"]:
                            state["first"] = True
                            _LOGGER.info("  first cloud token after %.1fs", time.monotonic() - start)
                        parts.append(tok)
                        state["chunks"] += 1
                        state["chars"] += len(tok)
                        if cancel_event is None or not cancel_event.is_set():
                            self._queue_event("output", "".join(parts))
                    if done:
                        break

        except urllib.error.HTTPError as e:
            detail = ""
            try:
                detail = e.read().decode("utf-8", "ignore")[:300]
            except Exception:
                pass
            if cancel_event is not None and cancel_event.is_set():
                self._queue_event("status", f"{target.name}: cancel requested")
                return raw
            _LOGGER.warning("cloud HTTP %s: %s", e.code, detail)
            self._queue_event("status", f"cloud HTTP {e.code}")
            return raw
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            if cancel_event is not None and cancel_event.is_set():
                self._queue_event("status", f"{target.name}: cancel requested")
                return raw
            _LOGGER.warning("cloud endpoint unavailable or stalled: %s", e)
            self._queue_event("status", f"cloud unavailable or stalled: {e}")
            return raw
        except json.JSONDecodeError as e:
            _LOGGER.warning("cloud returned non-JSON: %s", e)
            self._queue_event("status", f"cloud returned non-JSON: {e}")
            return raw
        except Exception as e:
            # cancel_watcher() closes the response from another thread to
            # unstick a blocking read. That close can raise types outside the
            # exception classes handled above (e.g. AttributeError from
            # http.client internals, observed on Windows) depending on
            # Python/OS. Route it through the same cancel/fallback path
            # instead of letting it propagate to worker()'s generic handler,
            # which would misreport a real cancel as an error.
            if cancel_event is not None and cancel_event.is_set():
                self._queue_event("status", f"{target.name}: cancel requested")
                return raw
            _LOGGER.warning("cloud request failed unexpectedly: %s", e)
            self._queue_event("status", f"cloud request failed: {e}")
            return raw
        finally:
            stop.set()
            self._close_active_response()

        refined = "".join(parts).strip()
        return refined or raw

    def on_refine(self) -> None:
        if self._busy or not self._targets:
            return
        raw = self._build_request_text()
        if not raw and not self._widget_text(self.error_log):
            messagebox.showwarning(
                self._t("no_prompt_title"),
                self._t("no_prompt_msg"),
            )
            return

        target = self._selected_target()
        if target is None:
            messagebox.showwarning(
                self._t("no_target_title"),
                self._t("empty_selection"),
            )
            return

        model = self.model_var.get().strip() or target.model or _default_ollama_model()

        if not agent_defaults_configured():
            status = detect_agent_stack()
            # Soft warn — refine still runs (clarity/compression does not require Caveman/CBM).
            proceed = messagebox.askyesnocancel(
                self._t("stack_incomplete_title"),
                self._t(
                    "stack_incomplete_msg",
                    status=format_agent_stack_status(status),
                ),
            )
            if proceed is None:
                return
            if proceed:
                if not status["setup_available"]:
                    messagebox.showwarning(
                        self._t("setup_missing_title"),
                        AGENT_STACK_INSTALL_GUIDE,
                    )
                    return
                self._set_busy(True, self._t("installing_before_refine"))

                def setup_worker() -> None:
                    try:
                        install_agent_stack(lambda _prompt: True)
                        ok, msg = True, None
                    except RuntimeError as e:
                        ok, msg = False, str(e)
                    self.after(0, lambda: self._on_setup_done(ok, msg, raw, target, model))

                threading.Thread(target=setup_worker, daemon=True).start()
                return

        self._do_refine(raw, target, model)

    def _on_setup_done(
        self, ok: bool, msg: str | None, raw: str, target: PromptTarget, model: str
    ) -> None:
        self._refresh_agent_stack()
        if not ok:
            self._set_busy(False, self._t("setup_incomplete_status"))
            if messagebox.askyesno(
                self._t("setup_incomplete_title"),
                self._t(
                    "setup_incomplete_msg",
                    error=msg or self._t("setup_default_error"),
                ),
            ):
                self._do_refine(raw, target, model)
            return
        self._do_refine(raw, target, model)

    def _do_refine(self, raw: str, target: PromptTarget, model: str) -> None:
        self._cancel_requested = False
        self._cancel_event = threading.Event()
        enrich = self._enrichment_kwargs()
        self._set_busy(True, self._t("refining_with", target=self._target_label(target)))
        self.log_text.configure(state=tk.NORMAL)
        self.log_text.delete("1.0", tk.END)
        self.log_text.configure(state=tk.DISABLED)
        self._install_log_handler()

        def worker() -> None:
            try:
                if enrich["scan_cbm"] or enrich["include_agent_context"] or enrich.get("log_text"):
                    self._queue_event(
                        "status",
                        self._t("enriching"),
                    )
                if target.kind == "cloud":
                    brief = self._refine_cloud(
                        raw, target, self._cancel_event, enrich=enrich
                    )
                else:
                    brief = refine_prompt(
                        raw,
                        model,
                        cancel_event=self._cancel_event,
                        **enrich,
                    )
                cancelled = bool(self._cancel_event and self._cancel_event.is_set())
                refined = wrap_brief(brief)
                if cancelled:
                    final, err = "", None
                elif not refined or refined == wrap_brief(raw):
                    final = ""
                    err = "backend did not return a refined result"
                else:
                    final, err = refined, None
            except Exception as e:  # pragma: no cover - UI fallback
                cancelled = False
                final = ""
                err = str(e)
            finally:
                self._remove_log_handler()
                self.after(0, lambda: self._on_refine_done(final, err, cancelled))

        threading.Thread(target=worker, daemon=True).start()

    def _on_refine_done(self, final: str, err: str | None, cancelled: bool) -> None:
        if not cancelled:
            self.out.delete("1.0", tk.END)
            self.out.insert("1.0", final)
        if cancelled:
            self._set_busy(False, self._t("refine_cancelled"))
            self.status.set(self._t("refine_cancelled"))
        elif err:
            self._set_busy(False, self._t("refine_error", error=err))
        else:
            self._set_busy(False, self._t("review_ready", count=len(final)))
        self._cancel_event = None
        self.raw.focus_set()

    def _clipboard_set(self, text: str) -> None:
        self.clipboard_clear()
        self.clipboard_append(text)
        self.update()

    def on_copy_only(self) -> None:
        text = self.out.get("1.0", tk.END).strip()
        if not text:
            messagebox.showwarning(
                self._t("nothing_copy_title"),
                self._t("nothing_copy_msg"),
            )
            return
        self._clipboard_set(text)
        self.status.set(self._t("copied_status", count=len(text)))

    def on_confirm(self) -> None:
        text = self.out.get("1.0", tk.END).strip()
        if not text:
            request_text = self._build_request_text()
            if not request_text and not self._widget_text(self.error_log):
                messagebox.showwarning(
                    self._t("nothing_confirm_title"),
                    self._t("nothing_confirm_msg"),
                )
                return
            messagebox.showinfo(
                self._t("refine_first_title"),
                self._t("refine_first_msg"),
            )
            return
        self._clipboard_set(text)
        self.status.set(self._t("confirmed_status", count=len(text)))
        messagebox.showinfo(
            self._t("copied_title"),
            self._t("copied_msg"),
        )

    def _drain_events(self) -> None:
        while True:
            try:
                kind, value = self._event_queue.get_nowait()
            except queue.Empty:
                break
            if kind == "log":
                self._append_log(value)
            elif kind == "status":
                self.progress_status_var.set(value)
                if not self._busy:
                    self.status.set(value)
            elif kind == "output":
                if self._cancel_requested:
                    continue
                self.out.delete("1.0", tk.END)
                self.out.insert("1.0", value)
        self.after(120, self._drain_events)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Desktop gate: clarity-first prompt refine (EN/VI/KO → clear English) "
            "-> confirm -> clipboard. Also shows Caveman / CBM agent-stack status."
        )
    )
    parser.add_argument(
        "--model",
        "-m",
        default=_default_ollama_model(),
        help=f"Default model / override (default: {_default_ollama_model()})",
    )
    parser.add_argument(
        "--backend",
        "-b",
        choices=("auto", "cloud", "ollama", "none"),
        default="auto",
        help="Filter targets shown in the UI (default: auto = all configured)",
    )
    parser.add_argument(
        "--raw",
        help="Optional initial raw prompt (otherwise start empty / paste in UI)",
    )
    args = parser.parse_args()

    app = PromptGateApp(model=args.model, backend=args.backend)
    if args.raw:
        app.raw.insert("1.0", args.raw)
    app.mainloop()


if __name__ == "__main__":
    main()
