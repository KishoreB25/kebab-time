from datetime import datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field


class Diet(str, Enum):
    veg = "veg"
    jain = "jain"
    eggetarian = "eggetarian"
    nonveg = "nonveg"


class Allergen(str, Enum):
    peanut = "peanut"
    tree_nut = "tree_nut"
    dairy = "dairy"
    gluten = "gluten"
    soy = "soy"
    egg = "egg"
    shellfish = "shellfish"


class City(str, Enum):
    Bengaluru = "Bengaluru"
    Mumbai = "Mumbai"
    Delhi = "Delhi"
    Hyderabad = "Hyderabad"
    Chennai = "Chennai"
    Pune = "Pune"


class StrictModel(BaseModel):
    # WHY: Reject unexpected fields (e.g. user_id, is_eval) so callers cannot escalate or spoof identity.
    model_config = ConfigDict(extra="forbid")


class SignupRequest(StrictModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=8, max_length=128)
    diet: Diet = Diet.veg
    allergens: list[Allergen] = Field(default_factory=list)
    budget: int = Field(default=500, gt=0, le=100_000)
    city: City = City.Bengaluru
    address: str | None = Field(default=None, max_length=300)


class LoginRequest(StrictModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=128)


class GoogleAuthRequest(StrictModel):
    # WHY: Never accept email or user_id from the client; derive identity strictly from verified Google ID token.
    credential: str = Field(min_length=20, max_length=4096)
    city: City = City.Bengaluru
    diet: Diet = Diet.veg


class ProfileResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    diet: Diet
    allergens: list[Allergen]
    budget: int
    city: City
    address: str | None
    lat: float
    lng: float


class ProfileUpdate(StrictModel):
    diet: Diet | None = None
    allergens: list[Allergen] | None = None
    budget: int | None = Field(default=None, gt=0, le=100_000)
    city: City | None = None
    address: str | None = Field(default=None, max_length=300)
    lat: float | None = Field(default=None, ge=-90.0, le=90.0)
    lng: float | None = Field(default=None, ge=-180.0, le=180.0)


class AuthResponse(BaseModel):
    token: str
    expires_at: datetime
    profile: ProfileResponse
    is_new_user: bool = False


class McpTokenCreatedResponse(BaseModel):
    token: str
    prefix: str
    expires_at: datetime


class McpTokenSummary(BaseModel):
    prefix: str
    created_at: datetime
    expires_at: datetime
    revoked_at: datetime | None


class EvalTokenRequest(StrictModel):
    diet: Diet
    allergens: list[Allergen] = Field(default_factory=list)
    city: City
    budget: int = Field(default=500, gt=0, le=100_000)


class EvalTokenResponse(BaseModel):
    token: str
