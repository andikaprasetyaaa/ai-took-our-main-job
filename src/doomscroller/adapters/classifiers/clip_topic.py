"""Optional local CLIP zero-shot visual *topic/aesthetic* classifier.

Deliberately designed for non-sensitive scene, style, and activity prompts
(e.g., fashion lookbook, skincare routine, desk setup, dance choreography) —
never demographic inference from faces.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, List, Optional, Tuple

from doomscroller.domain.models import ClassificationResult, InterestProfile, VideoItem


class ClipTopicClassifier:
    """Lazy-loaded OpenCLIP topic matcher. Falls back gracefully if deps are absent."""

    name = "clip_topic"

    def __init__(
        self,
        model_name: str = "ViT-B-32",
        pretrained: str = "laion2b_s34b_b79k",
        device: str = "cpu",
    ) -> None:
        self.model_name = model_name
        self.pretrained = pretrained
        self.device = device
        self._model: Any = None
        self._preprocess: Any = None
        self._tokenizer: Any = None
        self._torch: Any = None
        self._image_cls: Any = None
        self._load_error: Optional[str] = None

    @property
    def available(self) -> bool:
        if self._model is not None:
            return True
        if self._load_error is not None:
            return False
        try:
            self._ensure_loaded()
            return True
        except RuntimeError:
            return False

    def _ensure_loaded(self) -> None:
        if self._model is not None:
            return
        if self._load_error is not None:
            raise RuntimeError(self._load_error)
        try:
            import open_clip  # type: ignore
            import torch  # type: ignore
            from PIL import Image  # type: ignore
        except ImportError as exc:
            self._load_error = (
                "ClipTopicClassifier requires optional extras. "
                "Install with: pip install -e '.[vision]'"
            )
            raise RuntimeError(self._load_error) from exc

        model, _, preprocess = open_clip.create_model_and_transforms(
            self.model_name, pretrained=self.pretrained
        )
        model.to(self.device)
        model.eval()
        self._model = model
        self._preprocess = preprocess
        self._tokenizer = open_clip.get_tokenizer(self.model_name)
        self._torch = torch
        self._image_cls = Image

    def classify(self, item: VideoItem, profile: InterestProfile) -> ClassificationResult:
        if not item.frame_path:
            return ClassificationResult(
                score=0.0,
                label="skipped",
                classifier_name=self.name,
                reason="no_frame_path",
            )
        frame_file = Path(item.frame_path)
        if not frame_file.is_file():
            return ClassificationResult(
                score=0.0,
                label="skipped",
                classifier_name=self.name,
                reason="frame_file_missing",
            )
        prompts: List[str] = list(profile.positive_visual_prompts) + list(profile.negative_visual_prompts)
        pos_count = len(profile.positive_visual_prompts)
        if pos_count == 0:
            return ClassificationResult(
                score=0.0,
                label="skipped",
                classifier_name=self.name,
                reason="no_positive_visual_prompts",
            )

        self._ensure_loaded()
        torch = self._torch
        image = self._preprocess(self._image_cls.open(frame_file).convert("RGB")).unsqueeze(0).to(self.device)
        text = self._tokenizer(prompts).to(self.device)

        with torch.no_grad():
            image_features = self._model.encode_image(image)
            text_features = self._model.encode_text(text)
            image_features = image_features / image_features.norm(dim=-1, keepdim=True)
            text_features = text_features / text_features.norm(dim=-1, keepdim=True)
            probs = (100.0 * image_features @ text_features.T).softmax(dim=-1)[0].tolist()

        pos_score = float(sum(probs[:pos_count]))
        best_idx = max(range(pos_count), key=lambda i: probs[i])
        best_topic = profile.positive_visual_prompts[best_idx]
        matched_topics: Tuple[str, ...] = (best_topic,) if pos_score >= profile.like_threshold else ()
        label = "match" if pos_score >= profile.like_threshold else "other"

        return ClassificationResult(
            score=round(max(0.0, min(1.0, pos_score)), 4),
            label=label,
            classifier_name=self.name,
            matched_topics=matched_topics,
            reason=f"top_topic:{best_topic} ({probs[best_idx]:.2f})",
        )
