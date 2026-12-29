"""Scripted stand-ins for the graph store's language and embedding models."""

import hashlib
import re

from graphiti_core.embedder.client import EmbedderClient
from graphiti_core.llm_client.client import LLMClient
from graphiti_core.llm_client.config import LLMConfig

from app.utils.graph_store import EMBEDDING_DIMENSIONS

FACT = re.compile(r"(\w+):(\w+) (\w+) (\w+):(\w+)\.")


class ScriptedLLM(LLMClient):
    """Extracts facts written as ``Person:Anna CRITICIZES Organization:Council.``"""

    def __init__(self, fail_on=None):
        super().__init__(LLMConfig(api_key="unused", model="scripted"))
        self.fail_on = fail_on
        self.prompts = []

    async def _generate_response(self, *args, **kwargs):
        raise AssertionError("generate_response is overridden")

    async def generate_response(self, messages, response_model=None, **kwargs):
        prompt = "\n".join(str(message.content) for message in messages)
        self.prompts.append(prompt)
        name = response_model.__name__ if response_model else ""
        if name == "CombinedExtraction":
            current = re.search(
                r"<CURRENT MESSAGES>(.*?)</CURRENT MESSAGES>", prompt, re.DOTALL
            ).group(1)
            if self.fail_on and self.fail_on in current:
                raise RuntimeError("extraction failed")
            type_ids = {
                type_name: int(type_id)
                for type_id, type_name in re.findall(
                    r"['\"]entity_type_id['\"]: (\d+),\s*"
                    r"['\"]entity_type_name['\"]: ['\"](\w+)['\"]",
                    prompt,
                )
            }
            return self._extract(current, type_ids)
        return self._empty(response_model)

    @staticmethod
    def _extract(text, type_ids):
        entities, edges = {}, []
        for source_type, source, relation, target_type, target in FACT.findall(text):
            entities[source] = type_ids.get(source_type, 0)
            entities[target] = type_ids.get(target_type, 0)
            edges.append(
                {
                    "source_entity_name": source,
                    "target_entity_name": target,
                    "relation_type": relation,
                    "fact": f"{source} {relation.lower()} {target}",
                    "episode_indices": [0],
                }
            )
        return {
            "extracted_entities": [
                {"name": name, "entity_type_id": type_id}
                for name, type_id in entities.items()
            ],
            "edges": edges,
        }

    @staticmethod
    def _empty(response_model):
        if response_model is None:
            return {}
        values = {}
        for field_name, field in response_model.model_fields.items():
            if field.is_required():
                values[field_name] = [] if "list" in str(field.annotation) else None
        return values


class HashEmbedder(EmbedderClient):
    """Texts that share words get similar vectors."""

    async def create(self, input_data):
        text = input_data if isinstance(input_data, str) else input_data[0]
        vector = [0.0] * EMBEDDING_DIMENSIONS
        for word in re.findall(r"\w+", text.lower()):
            digest = hashlib.sha256(word.encode()).digest()
            vector[int.from_bytes(digest[:4], "big") % EMBEDDING_DIMENSIONS] += 1.0
        vector[0] += 0.01
        return vector

    async def create_batch(self, input_data_list):
        return [await self.create(text) for text in input_data_list]
