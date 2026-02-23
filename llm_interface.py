import json
from llm.gemini import GeminiProvider
from llm.openrouter import OpenRouterProvider
from llm import prompts

class LLMManager:
    def __init__(self):
        self.providers = {
            "gemini": GeminiProvider(),
            "openrouter": OpenRouterProvider()
        }
        self.provider_name = "gemini" # Can be switched via handle_change_model

    def _clean_json(self, text):
        text = text.strip()
        if text.startswith("```json"): text = text[7:]
        if text.endswith("```"): text = text[:-3]
        return json.loads(text.strip())

    def generate_summary(self, content):
        return self.providers[self.provider_name].generate(prompts.SUMMARY_PROMPT.format(content=content))

    def generate_plan(self, prompt_text, context, history, images=[], attached_files=[]): # <--- Add images arg
        # 1. Format code files as text blocks
        code_context = ""
        if attached_files:
            code_context = "\n\n--- ATTACHED CODE FILES ---\n"
            for f in attached_files:
                code_context += f"File: {f['name']}\nContent:\n{f['content']}\n---\n"

        # 2. Append to the main prompt
        full_prompt = prompts.WORKFLOW_PROMPT.format(
            prompt=prompt_text + code_context, 
            context=context, 
            history=self._format_history(history)
        )

        raw = self.providers[self.provider_name].generate(
            full_prompt,
            images=images, 
            is_json=True
        )
        return self._clean_json(raw)

    def generate_code(self, task, file_contexts, history, images=[]):
        raw = self.providers[self.provider_name].generate(
            prompts.CODE_GEN_PROMPT.format(task=task, file_contexts=file_contexts, history_text=self._format_history(history)),
            images=images, is_json=True
        )
        return self._clean_json(raw)

    def _format_history(self, history):
        if not history: return "No previous conversation."
        return "\n".join([f"{msg['role'].upper()}: {msg['content']}" for msg in history])