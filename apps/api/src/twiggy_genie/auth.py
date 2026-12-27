from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from twiggy_genie.database import get_session
from twiggy_genie.models import Cart, User, UserProfile
from twiggy_genie.schemas import LoginRequest, ProfileInput, ProfileOutput, ProfilePatch, SignupProfileInput, SignupRequest, TokenOutput
from twiggy_genie.security import get_current_user, hash_password, issue_bearer_token, verify_password

router = APIRouter()


def _create_account(
    session: Session,
    profile_input: ProfileInput | SignupProfileInput,
    *,
    email: str | None = None,
    password: str | None = None,
) -> tuple[User, str]:
    user = User(email=email, password_hash=hash_password(password) if password is not None else None)
    session.add(user)
    session.flush()
    profile = UserProfile(
        user_id=user.id,
        diet=profile_input.diet,
        allergens=profile_input.allergens,
        city=profile_input.city,
        address=profile_input.address,
        default_budget=profile_input.budget,
    )
    session.add_all([profile, Cart(user_id=user.id, version=0)])
    token = issue_bearer_token(session, user)
    session.flush()
    return user, token


def _profile_output(profile: UserProfile) -> ProfileOutput:
    return ProfileOutput(
        diet=profile.diet,
        allergens=profile.allergens,
        city=profile.city,
        budget=profile.default_budget,
        address=profile.address,
    )


@router.post("/api/eval/token", response_model=TokenOutput)
def create_eval_token(payload: ProfileInput, session: Session = Depends(get_session)) -> TokenOutput:
    with session.begin():
        _, token = _create_account(session, payload)
    return TokenOutput(token=token)


@router.post("/api/auth/signup", response_model=TokenOutput, status_code=status.HTTP_201_CREATED)
def signup(payload: SignupRequest, session: Session = Depends(get_session)) -> TokenOutput:
    try:
        with session.begin():
            _, token = _create_account(
                session,
                payload.profile,
                email=payload.email,
                password=payload.password,
            )
    except IntegrityError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="An account with this email already exists") from exc
    return TokenOutput(token=token)


@router.post("/api/auth/login", response_model=TokenOutput)
def login(payload: LoginRequest, session: Session = Depends(get_session)) -> TokenOutput:
    user = session.scalar(select(User).where(User.email == payload.email))
    if user is None or user.password_hash is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    token = issue_bearer_token(session, user)
    session.commit()
    return TokenOutput(token=token)


@router.get("/api/profile", response_model=ProfileOutput)
def get_profile(user: User = Depends(get_current_user)) -> ProfileOutput:
    if user.profile is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Profile not found")
    return _profile_output(user.profile)


@router.patch("/api/profile", response_model=ProfileOutput)
def update_profile(
    payload: ProfilePatch,
    response: Response,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> ProfileOutput:
    profile = user.profile
    if profile is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Profile not found")
    changes = payload.model_dump(exclude_unset=True)
    if not changes:
        return _profile_output(profile)
    for key, value in changes.items():
        setattr(profile, "default_budget" if key == "budget" else key, value)
    session.commit()
    response.status_code = status.HTTP_200_OK
    return _profile_output(profile)
