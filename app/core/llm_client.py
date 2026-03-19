import os
from dotenv import load_dotenv
from openai import OpenAI
# 1. Cargamos el .env (fundamental para la API KEY)
load_dotenv()


class LLMClient:

    def __init__(self, model="gpt-4o-mini"):
        self.client = OpenAI()
        self.model = model

    def chat(self, messages):

        response = self.client.chat.completions.create(
            model=self.model,
            messages=messages
        )

        return response.choices[0].message.content