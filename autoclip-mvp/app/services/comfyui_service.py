from __future__ import annotations

import json
import random
import time
from pathlib import Path
from typing import Any

import requests


class ComfyUIService:
    def __init__(self, base_url: str, workflow_template_path: Path) -> None:
        self.base_url = base_url.rstrip("/")
        self.workflow_template_path = workflow_template_path

    @property
    def configured(self) -> bool:
        return self.workflow_template_path.exists() and bool(self.base_url)

    def load_template(self) -> dict[str, Any]:
        if not self.workflow_template_path.exists():
            raise FileNotFoundError(f"Missing ComfyUI workflow template: {self.workflow_template_path}")
        return json.loads(self.workflow_template_path.read_text(encoding="utf-8"))

    def build_workflow(self, variables: dict[str, Any]) -> dict[str, Any]:
        template = self.load_template()
        return self._replace(template, {**variables, "seed": variables.get("seed", random.randint(1, 2**31 - 1))})

    def queue_prompt(self, workflow: dict[str, Any]) -> dict[str, Any]:
        response = requests.post(f"{self.base_url}/prompt", json={"prompt": workflow}, timeout=30)
        response.raise_for_status()
        return response.json()

    def submit_cover_job(self, positive_prompt: str, negative_prompt: str) -> dict[str, Any]:
        workflow = self.build_workflow(
            {
                "positive_prompt": positive_prompt,
                "negative_prompt": negative_prompt,
            }
        )
        return self.queue_prompt(workflow)

    def fetch_history(self, prompt_id: str) -> dict[str, Any]:
        response = requests.get(f"{self.base_url}/history/{prompt_id}", timeout=30)
        response.raise_for_status()
        return response.json()

    def extract_output_files(self, history_payload: dict[str, Any]) -> list[dict[str, Any]]:
        results: list[dict[str, Any]] = []
        for _prompt_id, payload in history_payload.items():
            outputs = payload.get("outputs", {})
            for node_id, node_output in outputs.items():
                for image in node_output.get("images", []):
                    results.append({"node_id": node_id, **image})
        return results

    def wait_for_outputs(self, prompt_id: str, attempts: int = 6, delay_seconds: int = 20) -> list[dict[str, Any]]:
        for index in range(max(1, attempts)):
            history = self.fetch_history(prompt_id)
            outputs = self.extract_output_files(history)
            if outputs:
                return outputs
            if index < attempts - 1:
                time.sleep(max(1, delay_seconds))
        return []

    def download_image(self, image: dict[str, Any]) -> bytes:
        params = {
            "filename": image.get("filename", ""),
            "subfolder": image.get("subfolder", ""),
            "type": image.get("type", "output"),
        }
        response = requests.get(f"{self.base_url}/view", params=params, timeout=60)
        response.raise_for_status()
        return response.content

    def _replace(self, value: Any, variables: dict[str, Any]) -> Any:
        if isinstance(value, dict):
            return {key: self._replace(inner, variables) for key, inner in value.items()}
        if isinstance(value, list):
            return [self._replace(inner, variables) for inner in value]
        if isinstance(value, str):
            result = value
            for key, inner in variables.items():
                result = result.replace(f"{{{{{key}}}}}", str(inner))
            return result
        return value
