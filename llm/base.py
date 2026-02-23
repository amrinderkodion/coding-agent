from abc import ABC, abstractmethod

class LLMProvider(ABC):
    @abstractmethod
    def generate(self, prompt: str, images: list = None, is_json: bool = False) -> str:
        pass