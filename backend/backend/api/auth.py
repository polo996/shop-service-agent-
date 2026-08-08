"""
认证 API：注册、登录、用户信息
"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, or_
from sqlalchemy.ext.asyncio import AsyncSession

from backend.database import get_db
from backend.models.user import User
from backend.schemas import RegisterRequest, LoginRequest, TokenResponse, UserInfo
from backend.services.auth_service import hash_password, verify_password, create_access_token
from backend.dependencies import get_current_user

router = APIRouter(prefix="/api/auth", tags=["认证"])


@router.post("/register", response_model=TokenResponse)
async def register(req: RegisterRequest, db: AsyncSession = Depends(get_db)):
    """用户注册（手机号或邮箱 + 密码）"""
    # 检查是否已存在
    conditions = []
    if req.phone:
        conditions.append(User.phone == req.phone)
    if req.email:
        conditions.append(User.email == req.email)

    if conditions:
        result = await db.execute(
            select(User).where(or_(*conditions))
        )
        existing = result.scalar_one_or_none()
        if existing:
            if existing.phone == req.phone:
                raise HTTPException(status_code=400, detail="该手机号已注册")
            raise HTTPException(status_code=400, detail="该邮箱已注册")

    user = User(
        phone=req.phone,
        email=req.email,
        password_hash=hash_password(req.password),
        nickname=req.nickname,
    )
    db.add(user)
    await db.flush()
    await db.refresh(user)

    token = create_access_token(user.id, {"is_admin": user.is_admin})
    return TokenResponse(
        access_token=token,
        user_id=user.id,
        nickname=user.nickname,
        is_admin=user.is_admin,
    )


@router.post("/login", response_model=TokenResponse)
async def login(req: LoginRequest, db: AsyncSession = Depends(get_db)):
    """用户登录（手机号或邮箱 + 密码）"""
    account = req.account.strip()

    # 尝试匹配手机号或邮箱
    result = await db.execute(
        select(User).where(
            or_(User.phone == account, User.email == account)
        )
    )
    user = result.scalar_one_or_none()
    if user is None:
        raise HTTPException(status_code=401, detail="账号不存在")

    if not verify_password(req.password, user.password_hash):
        raise HTTPException(status_code=401, detail="密码错误")

    if not user.is_active:
        raise HTTPException(status_code=403, detail="账号已被禁用")

    token = create_access_token(user.id, {"is_admin": user.is_admin})
    return TokenResponse(
        access_token=token,
        user_id=user.id,
        nickname=user.nickname,
        is_admin=user.is_admin,
    )


@router.get("/me", response_model=UserInfo)
async def get_me(current_user: User = Depends(get_current_user)):
    """获取当前登录用户信息"""
    return UserInfo(
        id=current_user.id,
        phone=current_user.phone,
        email=current_user.email,
        nickname=current_user.nickname,
        avatar_url=current_user.avatar_url,
        is_admin=current_user.is_admin,
        created_at=current_user.created_at.strftime("%Y-%m-%d %H:%M:%S") if current_user.created_at else "",
    )
