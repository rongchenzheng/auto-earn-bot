from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger(__name__)


class CommentGenerator:
    def __init__(self, settings: dict[str, Any]) -> None:
        ai = settings.get("ai", {})
        self.enabled = bool(ai.get("enabled", False))
        self.base_url = ai.get("base_url", "https://api.openai.com/v1")
        self.api_key = ai.get("api_key", "")
        self.model = ai.get("model", "gpt-4o-mini")

    def generate(self, platform: str, context: str = "") -> str:
        if not self.enabled or not self.api_key or self.api_key.startswith("你的"):
            return self._fallback(platform)

        try:
            from openai import OpenAI

            client = OpenAI(base_url=self.base_url, api_key=self.api_key)
            prompt = (
                f"你是{platform}用户，请针对以下内容写一条自然、简短、正面的中文评论，"
                f"15字以内，不要带广告、不要带链接、不要emoji堆砌。"
            )
            if context:
                prompt += f"\n内容摘要：{context[:300]}"

            response = client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": "只输出评论正文，不要解释。"},
                    {"role": "user", "content": prompt},
                ],
                max_tokens=60,
                temperature=0.8,
            )
            text = (response.choices[0].message.content or "").strip()
            return text or self._fallback(platform)
        except Exception as exc:
            logger.warning("AI 评论生成失败，使用兜底文案: %s", exc)
            return self._fallback(platform)

    @staticmethod
    def _fallback(platform: str) -> str:
        defaults = {
            "douyin": "不错，支持一下",
            "xiaohongshu": "收藏了，写得很好",
            "bilibili": "三连支持",
        }
        return defaults.get(platform, "支持一下")