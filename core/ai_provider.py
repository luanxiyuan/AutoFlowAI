from abc import ABC, abstractmethod
from typing import Dict, Any, Optional
import os
import json
import re

class AIProvider(ABC):
    @abstractmethod
    def analyze_intent(self, instruction: str, context: Dict[str, Any]) -> Dict[str, Any]:
        """
        Analyze natural language instruction and return structured intent.
        
        Args:
            instruction: The natural language command (e.g., "click 'Sign In'")
            context: Current execution context (DOM snippet, screenshot path, variables)
            
        Returns:
            Dict containing 'type', 'action', 'selector', 'value', etc.
        """
        pass

class DeepSeekProvider(AIProvider):
    """
    Real AI implementation using DeepSeek's models.
    Requires DEEPSEEK_API_KEY environment variable.
    """
    def __init__(self, model="deepseek-chat", api_key=None, base_url=None):
        self.model = model
        self.api_key = api_key or os.getenv("DEEPSEEK_API_KEY")
        self.base_url = base_url or os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
        if not self.api_key:
            print("⚠️ Warning: DeepSeek API Key not found. DeepSeekProvider will not work.")
        # Lazy import to avoid hard dependency when using MockAI
        self._client = None
        try:
            from openai import OpenAI  # type: ignore
            self._client = OpenAI(api_key=self.api_key, base_url=self.base_url)
        except Exception as e:
            print(f"⚠️ Warning: OpenAI client not available ({e}). Install 'openai' package to enable.")
        
    def analyze_intent(self, instruction: str, context: Dict[str, Any]) -> Dict[str, Any]:
        if not self.api_key:
            return {"type": "error", "message": "Missing API Key"}
        if not self._client:
            return {"type": "error", "message": "OpenAI client not initialized. Please install 'openai' package."}
        
        dom = context.get("dom_snippet", "")
        system_prompt = (
            "You are an automation testing assistant. "
            "Given a natural-language instruction and an HTML snippet, "
            "produce a minimal JSON describing the action to perform.\n\n"
            "For navigation instructions (e.g., 'open https://example.com'), return:\n"
            "{\"type\": \"navigation\", \"url\": \"https://example.com\"}\n\n"
            "For interaction instructions (e.g., 'click Sign In', 'type in email in email input'), return:\n"
            "{\"type\": \"interaction\", \"action\": \"click|fill|select|hover\", \"selectors\": [\"#id\", \".class\", \"[attr='value']\"], \"target_text\": \"text\", \"value\": \"text_to_type\"}\n\n"
            "CRITICAL RULES - MUST FOLLOW:\n"
            "1. ANALYSIS PROCESS (Do this FIRST before generating selectors):\n"
            "   - Step 1: CHECK instruction for CONTEXT keywords: 'popup', 'modal', 'dialog', 'window', 'overlay'\n"
            "   - Step 2: IF context keywords found:\n"
            "     - ONLY search for elements INSIDE these containers\n"
            "     - Look for: [role='dialog'], [role='modal'], .modal, .dialog, .popup, [aria-modal='true']\n"
            "     - CRITICAL: IGNORE ALL elements outside these containers\n"
            "     - CRITICAL: Even if an element outside has an ID, DO NOT use it\n"
            "   - Step 3: Find ALL matching elements (within context if specified)\n"
            "   - Step 4: For EACH matching element, CHECK if it has an 'id' attribute\n"
            "   - Step 5: If ANY element has an 'id', FIRST selector MUST be that ID ONLY\n"
            "     - CRITICAL: DO NOT add any context/qualifier to ID selector\n"
            "     - CRITICAL: ID selector should be just '#element-id', NOT '[role=\"dialog\"] #element-id'\n"
            "     - REASON: ID is unique, no need for additional qualification\n"
            "   - Step 6: Only if NO element has an 'id', then use other selectors\n"
            "     - Use class, type, or text-based selectors\n"
            "     - Example: 'button[type=\"submit\"]' or '.modal-btn'\n\n"
            "2. SELECTOR PRIORITY (Return as array in 'selectors' field):\n"
            "   - 1st PRIORITY: Element ID ONLY (e.g., '#submit-btn', '#login-button', '#email-auth-btn')\n"
            "     - IMPORTANT: ID selector MUST be just '#id', NO context qualifiers\n"
            "     - WRONG: '[role=\"dialog\"] #submit-btn'\n"
            "     - RIGHT: '#submit-btn'\n"
            "     - CRITICAL: If instruction has context (popup/modal), ONLY use IDs from that context\n"
            "   - 2nd PRIORITY: Element name attribute (e.g., '[name=\"submit\"]')\n"
            "   - 3rd PRIORITY: Specific class (e.g., '.btn-primary', '.submit-btn')\n"
            "   - 4th PRIORITY: Type + attribute (e.g., 'button[type=\"submit\"]', 'input[type=\"email\"]')\n"
            "     - IMPORTANT: This is the BEST selector when element has NO ID\n"
            "   - 5th PRIORITY: CSS combinator with text (e.g., '[role=\"dialog\"] button:has-text(\"Sign In\")')\n"
            "     - ONLY use context qualifiers when NO ID is available\n"
            "   - 6th PRIORITY: Generic text match (fallback)\n\n"
            "3. CONTEXT AWARENESS:\n"
            "   - If instruction contains 'popup', 'modal', 'dialog', 'window', 'overlay':\n"
            "     - Find elements INSIDE these containers FIRST\n"
            "     - Look for: [role='dialog'], [role='modal'], .modal, .dialog, .popup, [aria-modal='true']\n"
            "     - CRITICAL: IGNORE ALL elements outside these containers\n"
            "     - CRITICAL: Even if element outside has ID, DO NOT use it\n"
            "     - If element inside has ID: use just the ID (e.g., '#submit-btn')\n"
            "     - If element inside has NO ID: use other selectors (e.g., 'button[type=\"submit\"]')\n"
            "     - Example: If button has ID '#submit-btn', use '#submit-btn', NOT '[role=\"dialog\"] #submit-btn'\n"
            "     - Example: If button has NO ID, use 'button[type=\"submit\"]' or '[role=\"dialog\"] button:has-text(\"Sign In\")'\n"
            "   - If instruction contains 'header', 'footer', 'sidebar':\n"
            "     - Find elements in those specific areas\n"
            "   - If instruction contains 'below', 'after', 'next to':\n"
            "     - Use positional context to disambiguate\n\n"
            "4. JSON FORMAT:\n"
            "   - Return 'selectors' as an ARRAY of strings, not a single string\n"
            "   - Each selector should be a valid CSS selector\n"
            "   - Do NOT combine selectors with commas\n"
            "   - Example: {\"selectors\": [\"#submit-btn\", \"[name='submit']\", \".btn-primary\"]}\n\n"
            "5. EXAMPLES:\n"
            "   - HTML: '<button id=\"email-auth-btn\">Sign In</button>'\n"
            "     Instruction: 'click Sign In'\n"
            "     Result: {\"type\": \"interaction\", \"action\": \"click\", \"selectors\": [\"#email-auth-btn\"]}\n"
            "     Explanation: ID is unique, use just '#email-auth-btn'\n"
            "   - HTML: '<div role=\"dialog\"><button id=\"submit-btn\" class=\"btn-primary\">Submit</button></div>'\n"
            "     Instruction: 'click Submit in modal'\n"
            "     Result: {\"type\": \"interaction\", \"action\": \"click\", \"selectors\": [\"#submit-btn\"]}\n"
            "     Explanation: ID is unique, use just '#submit-btn', NOT '[role=\"dialog\"] #submit-btn'\n"
            "   - HTML: '<div id=\"header\"><button id=\"sign_in_header_button\">Sign In</button></div>\n"
            "           '<div role=\"dialog\"><button type=\"submit\" class=\"modal-btn\">Sign In</button></div>'\n"
            "     Instruction: 'click Sign In in popup window'\n"
            "     Result: {\"type\": \"interaction\", \"action\": \"click\", \"selectors\": [\"button[type='submit']\", \".modal-btn\"]}\n"
            "     Explanation: Modal button has NO ID, use type/class selectors. IGNORE header button ID\n"
            "   - HTML: '<input id=\"email\" type=\"email\" placeholder=\"Email\">'\n"
            "     Instruction: 'type in email'\n"
            "     Result: {\"type\": \"interaction\", \"action\": \"fill\", \"selectors\": [\"#email\"], \"value\": \"user@example.com\"}\n"
            "   - HTML: '<button class=\"btn-primary\">Submit</button>' (NO ID)\n"
            "     Instruction: 'click Submit'\n"
            "     Result: {\"type\": \"interaction\", \"action\": \"click\", \"selectors\": [\".btn-primary\", \"button[type='submit']\"]}\n"
            "     Explanation: No ID, so use class and type selectors\n"
        )
        user_prompt = (
            f"Instruction:\n{instruction}\n\n"
            f"HTML Snippet:\n{dom}\n\n"
            "Return valid JSON only, no additional text."
        )
        
        try:
            resp = self._client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                response_format={"type": "json_object"}
            )
            text = ""
            if resp and getattr(resp, "choices", None):
                msg = resp.choices[0].message
                text = getattr(msg, "content", "") or ""
            
            text = text.strip()
            # Remove potential code fences
            if text.startswith("```"):
                text = text.strip("`")
            try:
                data = json.loads(text)
            except Exception as e:
                # Fallback: simple heuristics if JSON parsing fails
                lower = instruction.lower()
                if "open " in lower and "http" in lower:
                    url = instruction.split("open ")[1].strip().strip("`").strip('"')
                    data = {"type": "navigation", "url": url}
                else:
                    data = {"type": "unknown", "raw": instruction}
            return data
        except Exception as e:
            return {"type": "error", "message": f"OpenAI call failed: {e}"}
