from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator, model_validator

from backend.cas import cas_problem, normalize_cas
from backend.names import clean_name, normalize_name


# one ingredient: an INCI name or a CAS number, with an optional blend weight
class Ingredient(BaseModel):
    type: Literal["inci", "cas"]
    value: str = Field(min_length=1, max_length=200)
    # strict: "70" (a string) or true is rejected instead of quietly becoming a number
    blend: Optional[float] = Field(default=None, gt=0, le=1_000_000, allow_inf_nan=False, strict=True)

    # clean the value before the length check: NFKC and tidy whitespace for inci, strip for cas
    @field_validator("value", mode="before")
    @classmethod
    def clean_value(cls, value, info):
        if not isinstance(value, str):
            return value
        if info.data.get("type") == "inci":
            return clean_name(value)
        return normalize_cas(value)


# the request body; checks that need the ingredient's number live here
class SummaryRequest(BaseModel):
    ingredients: list[Ingredient] = Field(min_length=1, max_length=20)

    @model_validator(mode="after")
    def check_ingredients(self):
        problems = []
        seen = {}
        for number, item in enumerate(self.ingredients, start=1):
            if item.type == "inci" and "(and)" in normalize_name(item.value):
                problems.append(
                    f"Ingredient {number} ({item.value!r}) contains \"(and)\". "
                    "Enter each component as its own ingredient."
                )
            if item.type == "cas":
                problem = cas_problem(item.value)
                if problem == "format":
                    problems.append(
                        f"Ingredient {number} ({item.value!r}): the CAS number format is wrong. "
                        "It should look like 64-17-5."
                    )
                elif problem == "check digit":
                    problems.append(
                        f"Ingredient {number} ({item.value!r}): the CAS check digit is wrong. "
                        "Check the number for a typo."
                    )

            key = (item.type, normalize_name(item.value) if item.type == "inci" else normalize_cas(item.value))
            if key in seen:
                problems.append(f"Ingredients {seen[key]} and {number} are the same ({item.value!r}).")
            else:
                seen[key] = number

        if problems:
            raise ValueError(" ".join(problems))
        return self
