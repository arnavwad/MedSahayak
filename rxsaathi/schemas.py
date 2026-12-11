"""Shapes of the data the AI must return.

The AI is forced to answer in exactly these JSON shapes (structured output),
so the rest of the app never has to guess what the AI meant.
"""
from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field


# ----------------------------------------------------------------- reading
class ReadItem(BaseModel):
    """One medicine line as it is written on the paper (or printed on the strip)."""

    raw_text: Optional[str] = Field(None, description="The whole line exactly as written, e.g. 'Tab. Dolo 650  1-0-1 x 5d after food'")
    name_as_written: Optional[str] = Field(None, description="Medicine name exactly as written. null if you cannot read it with high certainty.")
    possible_reading: Optional[str] = Field(None, description="Your best guess ONLY when name_as_written is null. Otherwise null.")
    form: Optional[Literal["tablet", "capsule", "syrup", "injection", "drops", "inhaler", "cream", "gel", "ointment", "powder", "other"]] = None
    strength_as_written: Optional[str] = Field(None, description="e.g. '650 mg', '40', '500mg/5ml'. Copy as written.")
    composition_as_written: Optional[str] = Field(None, description="Ingredients if printed, e.g. 'Paracetamol IP 650 mg' (mostly on medicine strips/boxes).")
    dose_as_written: Optional[str] = Field(None, description="Amount per intake, e.g. '1 tab', '1/2', '5 ml'.")
    frequency_as_written: Optional[str] = Field(None, description="e.g. '1-0-1', 'BD', 'TDS', 'OD', 'HS', 'SOS', 'once a week'.")
    timing_as_written: Optional[str] = Field(None, description="e.g. 'after food', 'AC', 'PC', 'before breakfast', 'empty stomach'.")
    duration_as_written: Optional[str] = Field(None, description="e.g. 'x 5 days', '5/7', '1 month', 'continue'.")
    instructions_as_written: Optional[str] = Field(None, description="Any other instruction for this medicine.")
    unclear_fields: list[str] = Field(default_factory=list, description="Names of fields you could not read clearly.")
    legibility: Literal["clear", "partly_unclear", "illegible"] = "clear"
    confidence: float = Field(0.8, ge=0, le=1, description="0-1, how sure you are about this line overall.")


class ReadResult(BaseModel):
    document_type: Literal["prescription", "medicine_pack", "lab_report", "other", "unreadable"] = "prescription"
    medicines: list[ReadItem] = Field(default_factory=list)
    diagnosis_as_written: Optional[str] = Field(None, description="Complaint/diagnosis exactly as written (e.g. 'c/o fever x 2 days'), else null.")
    advice_as_written: Optional[str] = Field(None, description="General advice written by the doctor, else null.")
    follow_up_as_written: Optional[str] = Field(None, description="Review / follow-up instruction, else null.")
    image_quality: Literal["good", "fair", "poor"] = "good"
    notes: Optional[str] = Field(None, description="Anything the patient should know about what could not be read.")


# ---------------------------------------------------------------- explaining
class MedExplanation(BaseModel):
    med_id: str
    simple_explanation: str = Field(..., description="2-4 short sentences in the target language, ONLY from the given facts.")
    precautions: list[str] = Field(default_factory=list, description="Up to 4 short points in the target language, ONLY from the given facts.")
    why_prescribed: Optional[str] = Field(None, description="Only if a reason is written on the prescription; otherwise null.")
    fact_ids_used: list[str] = Field(default_factory=list)


class ExplainResult(BaseModel):
    items: list[MedExplanation] = Field(default_factory=list)
    overall_summary: str = ""


# ------------------------------------------------------------------- Q & A
class QAResult(BaseModel):
    red_flag: bool = False
    red_flag_category: Optional[str] = None
    answer_found_in_facts: bool = False
    answer: str = ""
    fact_ids_used: list[str] = Field(default_factory=list)


# ------------------------------------------------------- why it was given
class WhyItem(BaseModel):
    ref: str = Field(..., description="The medicine ref from the input, e.g. r1:m0")
    reason: str = Field(..., description="At most 2 short sentences, in the target language.")
    basis: Literal["written", "likely", "unknown"] = "likely"
    fact_ids_used: list[str] = Field(default_factory=list)


class WhySummary(BaseModel):
    overall: str = Field(..., description="At most 3 short sentences, in the target language.")
    items: list[WhyItem] = Field(default_factory=list)


class TranslationItem(BaseModel):
    id: str
    text: str


class Translations(BaseModel):
    items: list[TranslationItem]


class MedOverview(BaseModel):
    """Common side effects, in one language, for a medicine we have no checked facts for."""
    known: bool = True
    side_effects: list[str] = Field(default_factory=list, description="Up to 4 common side effects, a few words each.")


class QuickFact(BaseModel):
    key: str
    known: bool = True
    what_en: str = ""
    used_en: str = ""
    what_hi: str = ""
    used_hi: str = ""
    what_mr: str = ""
    used_mr: str = ""


class QuickFacts(BaseModel):
    items: list[QuickFact]
