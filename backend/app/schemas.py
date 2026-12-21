import re
from pydantic import BaseModel, Field, ConfigDict, field_validator, model_validator
from typing import Literal
from zoneinfo import ZoneInfo
from .db import DEFAULT
from .matching import safe_url


class Strict(BaseModel):
    model_config = ConfigDict(
        extra="forbid", str_max_length=3000, str_strip_whitespace=True, allow_inf_nan=False
    )


class Settings(Strict):
    limit: int = Field(ge=1, le=50)
    perSource: int = Field(ge=1, le=50)
    zone: str
    weekends: bool
    discoverEnabled: bool = True
    matchEnabled: bool = True
    tailor: bool
    letter: bool
    email: bool
    employerApiEnabled: bool = True
    notify: bool
    followups: bool
    interviewTracking: bool = True
    reportEmail: bool
    mode: Literal["Manual", "Automatic"]
    first: int = Field(ge=1, le=90)
    second: int = Field(ge=2, le=180)
    schedule: dict[str, str]

    @model_validator(mode="after")
    def rules(self):
        try:
            ZoneInfo(self.zone)
        except Exception:
            raise ValueError("Invalid timezone")
        if (
            self.second <= self.first
            or self.schedule.keys() != DEFAULT["settings"]["schedule"].keys()
            or not all(re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", v) for v in self.schedule.values())
        ):
            raise ValueError("Invalid schedule")
        return self


class Preferences(Strict):
    roles: list[str] = Field(min_length=1)
    secondary: list[str]
    locations: list[str] = Field(min_length=1)
    modes: list[str] = Field(min_length=1)
    types: list[str] = Field(min_length=1)
    excluded: list[str]
    blocked: list[str]
    companies: list[str]
    industries: list[str]
    minimum: int = Field(ge=0)
    minimumStipend: int = Field(ge=0)
    maxYears: int = Field(ge=0, le=50)
    threshold: int = Field(ge=60, le=100)
    maxAge: int = Field(ge=1, le=2160)
    unknownSalary: Literal["Review", "Allow", "Skip"]
    unpaid: bool
    domestic: bool
    international: bool


class Setup(Strict):
    profile: dict[str, str | list[str]]
    preferences: Preferences
    settings: Settings
    resume: int | None = None
    verified: bool = False

    @model_validator(mode="after")
    def check(self):
        p = self.profile
        lists = {"education", "experience", "internships", "projects", "skills", "certifications"}
        if not lists.issubset(p) or any(isinstance(v, list) != (k in lists) for k, v in p.items()):
            raise ValueError("Invalid profile sections")
        if not p.get("name"):
            raise ValueError("Name required")
        if self.verified and (
            not self.resume
            or not re.fullmatch(r"[\w.+-]+@[\w.-]+\.\w+", p.get("email", ""))
            or not p["skills"]
        ):
            raise ValueError("Resume, skills and email required")
        for k in ["linkedin", "github", "portfolio"]:
            if p.get(k):
                safe_url(p[k])
        return self
