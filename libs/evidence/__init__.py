"""Evidence Pack 模块 — 结构化证据链与决策合成。"""

from libs.evidence.pack_builder import EvidencePackBuilder
from libs.evidence.synthesizer import DecisionSynthesizer
from libs.schemas.evidence_pack import (
    AgentOpinion,
    DecisionFactors,
    EvidenceItem,
    EvidencePack,
    EvidenceSource,
    EvidenceTier,
    SynthesisResult,
)

__all__ = [
    # Schemas
    "EvidenceItem",
    "EvidencePack",
    "EvidenceSource",
    "EvidenceTier",
    "AgentOpinion",
    "SynthesisResult",
    "DecisionFactors",
    # Builder
    "EvidencePackBuilder",
    # Synthesizer
    "DecisionSynthesizer",
]
