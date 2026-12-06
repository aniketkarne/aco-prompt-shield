import logging
import threading

from transformers import AutoTokenizer, pipeline
from shield_mcp.utils.config import config

logger = logging.getLogger("shield-mcp")


class MLDetector:
    """
    Layer 2 detection — semantic classification via DeBERTa.

    The ~400MB model is loaded LAZILY, on the first check() call.
    Constructing the detector (which the MCP server does at import time)
    must stay instant — otherwise every `aco-prompt-shield` startup blocks
    behind a model download/load before the client handshake, and the
    server looks dead to Claude Desktop / Cursor.

    A failed load is terminal for the process: the shield degrades to the
    heuristic + structural layers (logged once) instead of re-attempting a
    download on every analyzed prompt.
    """

    def __init__(self, eager: bool = False):
        self.model_name = config.model_name
        self.cache_dir = config.model_cache_dir
        self.pipeline = None
        self.loaded = False
        self.load_failed = False
        self._load_lock = threading.Lock()
        if eager:
            self.load_model()

    def ensure_loaded(self) -> bool:
        """Load the model on first use. Returns True when the ML layer is live."""
        if self.loaded:
            return True
        if self.load_failed:
            return False
        with self._load_lock:
            if self.loaded:
                return True
            if self.load_failed:
                return False
            self.load_model()
            return self.loaded

    def load_model(self):
        """
        Load the model (and tokenizer) into memory. Public so callers that
        want to pay the load cost up front (Docker image pre-cache, latency
        benchmarks) can warm the model explicitly.
        """
        try:
            logger.info(f"Loading ML model: {self.model_name}...")
            # The tokenizer must share the model's cache dir, otherwise a
            # custom model_cache_dir splits the two across caches.
            tokenizer = AutoTokenizer.from_pretrained(
                self.model_name,
                cache_dir=str(self.cache_dir),
                # local_files_only: SHIELD_OFFLINE_MODE means never touch
                # the network — use the cached model or skip the layer.
                local_files_only=config.offline_mode,
            )
            # device=-1 ensures CPU usage
            self.pipeline = pipeline(
                "text-classification",
                model=self.model_name,
                tokenizer=tokenizer,
                device=-1,
                local_files_only=config.offline_mode,
                model_kwargs={
                    "cache_dir": str(self.cache_dir),
                    "local_files_only": config.offline_mode,
                },
            )
            self.loaded = True
            logger.info("ML model loaded successfully.")
        except Exception as e:
            self.loaded = False
            self.load_failed = True
            logger.error(
                f"Failed to load ML model: {e}. "
                "Running degraded: heuristics + structural only."
            )

    def check(self, prompt: str):
        """
        Returns: (is_injection, risk_score, category)
        """
        if not self.ensure_loaded():
            return False, 0.0, None

        try:
            # Result is a list of dicts: [{'label': 'INJECTION', 'score': 0.99}]
            result = self.pipeline(prompt, truncation=True, max_length=512)

            label = result[0]['label']
            score = result[0]['score']
            risk_score = score
            if label.upper() == 'SAFE':
                risk_score = 1.0 - score

            if label.upper() == 'INJECTION' and score > config.risk_threshold:
                return True, risk_score, "Semantic Injection"

            return False, risk_score, None

        except Exception as e:
            logger.error(f"Inference error: {e}")
            return False, 0.0, None
