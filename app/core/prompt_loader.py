from pathlib import Path

class PromptLoader:

    def __init__(self):
        self.base_path=Path("prompts")

    def load(self,name:str) -> str:
        file_path=self.base_path/name
        return file_path.read_text(encoding="utf-8")