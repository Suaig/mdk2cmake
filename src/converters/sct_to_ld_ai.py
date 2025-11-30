"""
AI-powered SCT to GNU LD converter.

Uses AI APIs (OpenAI or Anthropic) to convert complex scatter files
to GNU linker scripts.
"""

import json
from typing import Literal

import httpx

from src.models import KeilTarget
from src.utils.logger import logger


class SctToLdAiConverter:
    """AI-powered converter from SCT scatter files to GNU LD linker scripts."""

    # Default API endpoints
    OPENAI_ENDPOINT = "https://api.openai.com/v1/chat/completions"
    ANTHROPIC_ENDPOINT = "https://api.anthropic.com/v1/messages"

    # Default models
    DEFAULT_OPENAI_MODEL = "gpt-4o"
    DEFAULT_ANTHROPIC_MODEL = "claude-3-5-sonnet-20241022"

    # Conversion prompt template
    PROMPT_TEMPLATE = """You are an embedded systems expert specializing in ARM microcontrollers and linker scripts.

Convert the following ARM Keil scatter file (.sct) to a GNU linker script (.ld).

Target device: {device}
CPU: {cpu}
Memory configuration:
- FLASH: Start address {flash_start}, size {flash_size}
- RAM: Start address {ram_start}, size {ram_size}

Keil Scatter File (.sct) content:
```
{sct_content}
```

Requirements:
1. Generate a complete, valid GNU LD linker script
2. Use ENTRY(Reset_Handler) as the entry point
3. Define _estack at the top of RAM
4. Include proper memory regions (MEMORY block)
5. Include all necessary sections: .isr_vector, .text, .rodata, .data, .bss
6. Handle ARM exception handling sections (.ARM.extab, .ARM.exidx)
7. Include init_array and fini_array for C++ support
8. Define symbols for startup code: _sidata, _sdata, _edata, _sbss, _ebss
9. Include heap and stack allocation with _Min_Heap_Size and _Min_Stack_Size

Output ONLY the GNU linker script content, no explanations or markdown formatting.
Start directly with the first line of the linker script."""

    def __init__(
        self,
        api_type: Literal["openai", "anthropic"],
        api_key: str,
        api_endpoint: str | None = None,
        model: str | None = None,
    ) -> None:
        """
        Initialize the AI converter.

        :param api_type: Type of API to use ("openai" or "anthropic").
        :param api_key: API key for authentication.
        :param api_endpoint: Custom API endpoint URL (optional).
        :param model: Model name to use (optional).
        """
        self.api_type = api_type
        self.api_key = api_key

        # Set endpoint
        if api_endpoint:
            self.api_endpoint = api_endpoint
        elif api_type == "openai":
            self.api_endpoint = self.OPENAI_ENDPOINT
        else:
            self.api_endpoint = self.ANTHROPIC_ENDPOINT

        # Set model
        if model:
            self.model = model
        elif api_type == "openai":
            self.model = self.DEFAULT_OPENAI_MODEL
        else:
            self.model = self.DEFAULT_ANTHROPIC_MODEL

        self._client = httpx.Client(timeout=60.0)

    def convert(self, sct_content: str, target: KeilTarget) -> str:
        """
        Convert SCT content to GNU LD script using AI.

        :param sct_content: Raw SCT file content.
        :param target: Keil target configuration.
        :return: GNU LD script content.
        :raises httpx.HTTPStatusError: If API request fails.
        :raises ValueError: If response cannot be parsed.
        """
        logger.info("Converting SCT to GNU LD script using %s API", self.api_type)

        # Build the prompt
        prompt = self._build_prompt(sct_content, target)

        # Call the appropriate API
        if self.api_type == "openai":
            response = self._call_openai_api(prompt)
        else:
            response = self._call_anthropic_api(prompt)

        # Clean up the response
        ld_content = self._clean_response(response)

        logger.info("Successfully generated GNU LD script via AI")
        return ld_content

    def _build_prompt(self, sct_content: str, target: KeilTarget) -> str:
        """
        Build the conversion prompt.

        :param sct_content: Raw SCT content.
        :param target: Keil target configuration.
        :return: Formatted prompt string.
        """
        return self.PROMPT_TEMPLATE.format(
            device=target.device,
            cpu=target.cpu,
            flash_start=f"0x{target.flash_start:08X}",
            flash_size=f"0x{target.flash_size:X} ({target.flash_size // 1024}KB)",
            ram_start=f"0x{target.ram_start:08X}",
            ram_size=f"0x{target.ram_size:X} ({target.ram_size // 1024}KB)",
            sct_content=sct_content,
        )

    def _call_openai_api(self, prompt: str) -> str:
        """
        Call OpenAI-compatible API.

        :param prompt: The prompt to send.
        :return: Model response text.
        """
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        payload = {
            "model": self.model,
            "messages": [
                {
                    "role": "system",
                    "content": "You are an embedded systems expert. Generate only the requested output without any explanations or markdown formatting.",
                },
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.1,  # Low temperature for consistent output
            "max_tokens": 4096,
        }

        logger.debug("Calling OpenAI API: %s", self.api_endpoint)

        response = self._client.post(
            self.api_endpoint,
            headers=headers,
            json=payload,
        )
        response.raise_for_status()

        data = response.json()
        return data["choices"][0]["message"]["content"]

    def _call_anthropic_api(self, prompt: str) -> str:
        """
        Call Anthropic API.

        :param prompt: The prompt to send.
        :return: Model response text.
        """
        headers = {
            "x-api-key": self.api_key,
            "anthropic-version": "2023-06-01",
            "Content-Type": "application/json",
        }

        payload = {
            "model": self.model,
            "max_tokens": 4096,
            "messages": [{"role": "user", "content": prompt}],
            "system": "You are an embedded systems expert. Generate only the requested output without any explanations or markdown formatting.",
        }

        logger.debug("Calling Anthropic API: %s", self.api_endpoint)

        response = self._client.post(
            self.api_endpoint,
            headers=headers,
            json=payload,
        )
        response.raise_for_status()

        data = response.json()
        return data["content"][0]["text"]

    def _clean_response(self, response: str) -> str:
        """
        Clean up AI response to extract just the linker script.

        :param response: Raw AI response.
        :return: Cleaned linker script content.
        """
        content = response.strip()

        # Remove markdown code blocks if present
        if content.startswith("```"):
            # Find the end of the first line (language specifier)
            first_newline = content.find("\n")
            if first_newline != -1:
                content = content[first_newline + 1 :]

            # Remove closing ```
            if content.endswith("```"):
                content = content[:-3].rstrip()

        return content

    def close(self) -> None:
        """Close the HTTP client."""
        self._client.close()

    def __enter__(self) -> "SctToLdAiConverter":
        """Context manager entry."""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        """Context manager exit."""
        self.close()
