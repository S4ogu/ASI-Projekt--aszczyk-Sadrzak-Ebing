"""Kontrakt API: schematy Pydantic żądania i odpowiedzi.

Pola PredictRequest = cechy modelu z project.yaml (ALLOWED FEATURES datasetu
online_shoppers). EXCLUDED FEATURES (PageValues) nie należą do kontraktu - extra="forbid" odrzuca je z kodem 422.
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Month = Literal["Feb", "Mar", "May", "June", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
VisitorType = Literal["Returning_Visitor", "New_Visitor", "Other"]


class PredictRequest(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "examples": [
                {
                    "Administrative": 2,
                    "Administrative_Duration": 64.0,
                    "Informational": 0,
                    "Informational_Duration": 0.0,
                    "ProductRelated": 30,
                    "ProductRelated_Duration": 1200.5,
                    "BounceRates": 0.01,
                    "ExitRates": 0.03,
                    "SpecialDay": 0.0,
                    "Month": "Nov",
                    "OperatingSystems": 2,
                    "Browser": 2,
                    "Region": 1,
                    "TrafficType": 2,
                    "VisitorType": "Returning_Visitor",
                    "Weekend": False,
                }
            ]
        },
    )

    # numeryczne
    Administrative: int = Field(ge=0)
    Administrative_Duration: float = Field(ge=0)
    Informational: int = Field(ge=0)
    Informational_Duration: float = Field(ge=0)
    ProductRelated: int = Field(ge=0)
    ProductRelated_Duration: float = Field(ge=0)
    BounceRates: float = Field(ge=0, le=1)
    ExitRates: float = Field(ge=0, le=1)
    SpecialDay: float = Field(ge=0, le=1)
    # kategoryczne (zakresy zgodne z kategoriami w data.normalize_input)
    Month: Month
    OperatingSystems: int = Field(ge=1, le=8)
    Browser: int = Field(ge=1, le=13)
    Region: int = Field(ge=1, le=9)
    TrafficType: int = Field(ge=1, le=20)
    VisitorType: VisitorType
    Weekend: bool


class PredictResponse(BaseModel):
    model_config = ConfigDict(protected_namespaces=())

    label: int = Field(description="1 = sesja zakończy się zakupem (Revenue = true), 0 = nie")
    probability: float = Field(ge=0, le=1, description="Prawdopodobieństwo klasy pozytywnej")
    model_version: str


class HealthResponse(BaseModel):
    model_config = ConfigDict(protected_namespaces=())

    status: str
    model_version: str
    persistence: str
