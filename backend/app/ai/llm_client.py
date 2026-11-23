"""Provider-Agnostic Structured LLM Client.

Supports OpenAI, Gemini, Groq, and local Ollama with deterministic decoding (temperature=0.1),
Pydantic v2 schema validation, and a deterministic offline fallback generator when
no API key is available or offline mode is requested.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Dict, List, Optional
import httpx
import jinja2
from pydantic import BaseModel, Field

from app.ai.context_builder import CompressedASTContext


class GeneratedSpec(BaseModel):
    """Structured task specification output."""
    task_id: str
    title: str
    instruction_markdown: str
    referenced_symbols: List[str] = Field(default_factory=list)
    generation_provider: str = "offline"


class LLMClient:
    """Structured LLM client with strict temperature=0.1 and offline resilience."""

    def __init__(
        self,
        provider: Optional[str] = None,
        api_key: Optional[str] = None,
        prompts_dir: Optional[Path] = None,
    ) -> None:
        self.provider = (provider or os.getenv("TASKFORGE_LLM_PROVIDER", "offline")).lower()
        self.api_key = api_key or os.getenv(f"{self.provider.upper()}_API_KEY", "")
        self.prompts_dir = prompts_dir or Path(__file__).parent / "prompts"

        # Initialize Jinja2 environment
        self.jinja_env = jinja2.Environment(
            loader=jinja2.FileSystemLoader(str(self.prompts_dir)),
            autoescape=False,
            trim_blocks=True,
            lstrip_blocks=True,
        )

    def render_prompt(self, template_name: str, **kwargs: Any) -> str:
        """Render a standalone Jinja prompt template."""
        template = self.jinja_env.get_template(template_name)
        return template.render(**kwargs)

    def generate_instruction(
        self,
        context: CompressedASTContext,
        template_name: str = "reverse_spec.jinja",
        title: Optional[str] = None,
    ) -> GeneratedSpec:
        """Generate Harbor instruction.md using LLM or deterministic fallback."""
        task_title = title or f"Implement {context.task_id.replace('-', ' ').title()}"

        # If offline provider or missing credentials, execute deterministic generator
        if self.provider == "offline" or not self.api_key:
            return self._generate_offline_instruction(context, task_title)

        prompt = self.render_prompt(
            template_name,
            context=context,
            title=task_title,
        )

        try:
            if self.provider in ("openai", "groq"):
                instruction_md = self._call_openai_compatible(prompt)
            elif self.provider == "gemini":
                instruction_md = self._call_gemini(prompt)
            elif self.provider == "ollama":
                instruction_md = self._call_ollama(prompt)
            else:
                instruction_md = self._generate_offline_instruction(context, task_title).instruction_markdown

            return GeneratedSpec(
                task_id=context.task_id,
                title=task_title,
                instruction_markdown=instruction_md,
                referenced_symbols=context.allowed_symbols,
                generation_provider=self.provider,
            )
        except Exception:
            # Fallback to offline generation on network/API failure (Invariant 6: Demo Resilience)
            return self._generate_offline_instruction(context, task_title)

    def patch_instruction(
        self,
        current_instruction: str,
        missing_symbols: List[str],
    ) -> str:
        """Surgically patch instruction.md with missing symbols flagged by ambiguity linter."""
        if not missing_symbols:
            return current_instruction

        if self.provider == "offline" or not self.api_key:
            return self._patch_offline_instruction(current_instruction, missing_symbols)

        prompt = self.render_prompt(
            "spec_patch.jinja",
            current_instruction=current_instruction,
            missing_symbols=missing_symbols,
        )

        try:
            if self.provider in ("openai", "groq"):
                return self._call_openai_compatible(prompt)
            elif self.provider == "gemini":
                return self._call_gemini(prompt)
            elif self.provider == "ollama":
                return self._call_ollama(prompt)
            return self._patch_offline_instruction(current_instruction, missing_symbols)
        except Exception:
            return self._patch_offline_instruction(current_instruction, missing_symbols)

    # --- Deterministic Offline Generators ---

    def _generate_offline_instruction(
        self,
        context: CompressedASTContext,
        title: str,
    ) -> GeneratedSpec:
        """Deterministic template-based Harbor instruction synthesizer."""
        target_files_str = ", ".join(f"`{f}`" for f in context.target_files)
        symbols_str = ", ".join(f"`{s}`" for s in context.allowed_symbols)

        sig_lines = []
        for sig in context.signature_diffs:
            sig_lines.append(f"- `{sig}`")
        if not sig_lines:
            for s in context.allowed_symbols:
                sig_lines.append(f"- `{s}(...)`")

        lines = [
            f"# {title}",
            "",
            "## Overview",
            f"This task requires implementing and testing functionality in {target_files_str}.",
            "All modifications must adhere strictly to repository architectural standards and existing interfaces.",
            "",
            "## Requirements",
            f"1. Implement the required feature contracts touching target modules: {target_files_str}.",
            f"2. Ensure all public symbols ({symbols_str}) are exposed with exact signatures and parameter types.",
            "3. Handle input boundary conditions, default arguments, and error cases appropriately.",
            "4. Do not introduce any third-party dependencies not already present in the repository lockfile.",
            "",
            "## Method & Interface Specifications",
            "The following function signatures, methods, or interfaces must be implemented:",
            "\n".join(sig_lines),
            "",
            "## Verification",
            f"The implementation is verified by executing the test command inside the environment:",
            "```bash",
            f"{context.test_runner}",
            "```",
            "All new feature tests and existing regression tests must pass with 100% green status.",
        ]

        return GeneratedSpec(
            task_id=context.task_id,
            title=title,
            instruction_markdown="\n".join(lines),
            referenced_symbols=context.allowed_symbols,
            generation_provider="offline",
        )

    def _patch_offline_instruction(
        self,
        current_instruction: str,
        missing_symbols: List[str],
    ) -> str:
        """Deterministically append missing symbol specifications to instruction.md."""
        patch_lines = [
            "",
            "### Additional Contract Requirements",
            "The following symbols and edge-case contracts must also be explicitly implemented and tested:",
        ]
        for sym in missing_symbols:
            patch_lines.append(f"- `{sym}`: Ensure correct behavior, boundary checking, and exact return types.")

        return current_instruction + "\n" + "\n".join(patch_lines)

    # --- Cloud & Local Provider Wrappers ---

    def _call_openai_compatible(self, prompt: str) -> str:
        url = "https://api.openai.com/v1/chat/completions"
        model = "gpt-4o-mini"
        if self.provider == "groq":
            url = "https://api.groq.com/openai/v1/chat/completions"
            model = "llama-3.1-70b-versatile"

        payload = {
            "model": model,
            "messages": [
                {"role": "system", "content": "You are a precise benchmark specification generator adhering strictly to Harbor Spec v1.4."},
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.1,
        }
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        with httpx.Client(timeout=30.0) as client:
            resp = client.post(url, json=payload, headers=headers)
            resp.raise_for_status()
            data = resp.json()
            return data["choices"][0]["message"]["content"].strip()

    def _call_gemini(self, prompt: str) -> str:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={self.api_key}"
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.1},
        }
        with httpx.Client(timeout=30.0) as client:
            resp = client.post(url, json=payload)
            resp.raise_for_status()
            data = resp.json()
            return data["candidates"][0]["content"]["parts"][0]["text"].strip()

    def _call_ollama(self, prompt: str) -> str:
        host = os.getenv("OLLAMA_HOST", "http://localhost:11434")
        url = f"{host}/api/generate"
        payload = {
            "model": "llama3",
            "prompt": prompt,
            "stream": False,
            "options": {"temperature": 0.1},
        }
        with httpx.Client(timeout=60.0) as client:
            resp = client.post(url, json=payload)
            resp.raise_for_status()
            data = resp.json()
            return data["response"].strip()
