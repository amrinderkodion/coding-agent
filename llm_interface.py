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

    @property
    def current_model_key(self):
        provider = self.providers[self.provider_name]
        return getattr(provider, "current_model_key", "default")

    def _clean_json(self, text):
        text = text.strip()
        if text.startswith("```json"): text = text[7:]
        if text.endswith("```"): text = text[:-3]
        return json.loads(text.strip())

    def generate_summary(self, content):
        return self.providers[self.provider_name].generate(prompts.SUMMARY_PROMPT.format(content=content))

    def generate_plan(self, prompt_text, context, history, images=[], attached_files=[], vision_analysis=""): # <--- Add images arg
        # 1. Format code files as text blocks
        code_context = ""
        if attached_files:
            code_context = "\n\n--- ATTACHED CODE FILES ---\n"
            for f in attached_files:
                code_context += f"File: {f['name']}\nContent:\n{f['content']}\n---\n"

        if vision_analysis:
            template = prompts.FALLBACK_WORKFLOW_PROMPT
            # Pass the analysis text into the fallback template
            full_prompt = template.format(
                vision_analysis=vision_analysis,
                prompt=prompt_text,
                context=context,
                code_context=code_context,
                history=self._format_history(history)
            )
        else:
            template = prompts.NATIVE_VISION_WORKFLOW_PROMPT
            full_prompt = template.format(
                prompt=prompt_text,
                context=context,
                code_context=code_context,
                history=self._format_history(history)
            )

        raw = self.providers[self.provider_name].generate(
            full_prompt,
            images=images, 
            is_json=True,
        )
        return self._clean_json(raw)

    def generate_code(self, task, file_contexts, history, images=[], vision_analysis=""):
        if vision_analysis:
            template = prompts.FALLBACK_CODE_GEN_PROMPT
            formatted_prompt = template.format(
                vision_analysis=vision_analysis,
                task=task,
                file_contexts=file_contexts,
                history_text=self._format_history(history)
            )
        else:
            template = prompts.NATIVE_CODE_GEN_PROMPT
            formatted_prompt = template.format(
                task=task,
                file_contexts=file_contexts,
                history_text=self._format_history(history)
            )
        
        raw = self.providers[self.provider_name].generate(
            formatted_prompt,
            images=images, is_json=True,
        )
        return self._clean_json(raw)

    def _format_history(self, history):
        if not history: return "No previous conversation."
        return "\n".join([f"{msg['role'].upper()}: {msg['content']}" for msg in history])