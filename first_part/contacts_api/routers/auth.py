from fastapi import APIRouter, Depends, HTTPException, status, BackgroundTasks, Request, UploadFile, File
from datetime import timedelta
from sqlalchemy.orm import Session

from contacts_api.database import get_db
from contacts_api.schemas import UserCreate, UserLogin, UserResponse, TokenSchema, RequestEmail
from contacts_api.crud import UserCRUD
from contacts_api.auth import auth_service
from contacts_api.email_service import send_verification_email
from contacts_api.cloudinary_service import  upload_avatar
from contacts_api.models import User
from contacts_api.schemas import ResetPasswordRequest
from contacts_api.email_service import send_reset_password_email

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/register", response_model=UserResponse, status_code=201)
async def register(
    user: UserCreate,
    background_tasks: BackgroundTasks,
    request: Request,
    db: Session = Depends(get_db)
):
    existing_user = await UserCRUD.get_user_by_email(user.email, db)
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="User with this email already exists"
        )
    new_user = await UserCRUD.create_user(user, db)

    background_tasks.add_task(
        send_verification_email,
        new_user.email,
        new_user.first_name,
        str(request.base_url)
    )

    return new_user


@router.get("/confirmed_email/{token}")
async def confirmed_email(token: str, db: Session = Depends(get_db)):
    email = await auth_service.get_email_from_token(token)
    user = await UserCRUD.get_user_by_email(email, db)

    if user is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Verification error")

    if user.is_verified:
        return {"message": "Your email is already confirmed"}

    await UserCRUD.confirm_email(email, db)
    return {"message": "Email confirmed successfully"}


@router.post("/request_email")
async def request_email(
    body: RequestEmail,
    background_tasks: BackgroundTasks,
    request: Request,
    db: Session = Depends(get_db)
):
    user = await UserCRUD.get_user_by_email(body.email, db)

    if user and user.is_verified:
        return {"message": "Your email is already confirmed"}

    if user:
        background_tasks.add_task(
            send_verification_email,
            user.email,
            user.first_name,
            str(request.base_url)
        )

    return {"message": "Check your email for confirmation"}


@router.post("/login", response_model=TokenSchema)
async def login(user_data: UserLogin, db: Session = Depends(get_db)):
    db_user = await UserCRUD.get_user_by_email(user_data.email, db)
    if not db_user or not auth_service.verify_password(user_data.password, db_user.password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password"
        )

    if not db_user.is_verified:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Email not confirmed"
        )

    access_token_expires = timedelta(minutes=auth_service.ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = await auth_service.create_access_token(
        data={"sub": db_user.email},
        expires_delta=access_token_expires.total_seconds()
    )
    refresh_token = await auth_service.create_refresh_token(
        data={"sub": db_user.email}
    )

    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer"
    }


@router.post("/refresh", response_model=TokenSchema)
async def refresh(refresh_token: str, db: Session = Depends(get_db)):
    email = await auth_service.decode_refresh_token(refresh_token)
    user = await UserCRUD.get_user_by_email(email, db)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found"
        )

    access_token_expires = timedelta(minutes=auth_service.ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = await auth_service.create_access_token(
        data={"sub": user.email},
        expires_delta=access_token_expires.total_seconds()
    )
    new_refresh_token = await auth_service.create_refresh_token(
        data={"sub": user.email}
    )

    return {
        "access_token": access_token,
        "refresh_token": new_refresh_token,
        "token_type": "bearer"
    }

@router.patch("/avatar", response_model=UserResponse)
async def update_avatar_user(
    file: UploadFile = File(),
    current_user: User = Depends(auth_service.get_current_user),
    db: Session = Depends(get_db)
):
    avatar_url = upload_avatar(file.file, current_user.email)
    user = await UserCRUD.update_avatar(current_user.email, avatar_url, db)

    from contacts_api.redis_service import invalidate_cached_user
    invalidate_cached_user(current_user.email)

    return user

@router.post("/forgot_password")
async def forgot_password(
        body: RequestEmail,
        background_tasks: BackgroundTasks,
        request: Request,
        db: Session = Depends(get_db)
):
    user = await UserCRUD.get_user_by_email(body.email, db)

    if user:
        background_tasks.add_task(
            send_reset_password_email,
            user.email,
            user.first_name,
            str(request.base_url)
        )

    return {"message": "If this email exists, a reset link has been sent"}

@router.post("/reset_password/{token}")
async def reset_password(token:str, body: ResetPasswordRequest, db: Session = Depends(get_db)):
    email = await auth_service.get_email_from_token(token)
    user = await UserCRUD.get_user_by_email(email, db)

    if user is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid token")

    new_hashed_password = auth_service.get_password_hash(body.new_password)
    await UserCRUD.update_password(email, new_hashed_password, db)

    from contacts_api.redis_service import invalidate_cached_user
    invalidate_cached_user(email)

    return {"message": "Password has been reset successfully"}
