from app.repositories.admin_repository import AdminRepository
from app.schemas.admin_user_create import AdminUserCreate
from app.schemas.admin_user_response import AdminUserResponse
from app.security.password import hash_password


class AdminService:

    def __init__(self):
        self.repository = AdminRepository()

    def list_users(self) -> list[AdminUserResponse]:
        rows = self.repository.list_users()

        return [
            AdminUserResponse(
                id=row[0],
                username=row[1],
                role=row[2],
                is_active=row[3],
                created_at=row[4],
            )
            for row in rows
        ]

    def create_user(
        self,
        data: AdminUserCreate,
    ) -> AdminUserResponse:

        password_hash = hash_password(data.password)

        row = self.repository.create_user(
            username=data.username,
            password_hash=password_hash,
            role=data.role,
        )

        return AdminUserResponse(
            id=row[0],
            username=row[1],
            role=row[2],
            is_active=row[3],
            created_at=row[4],
        )

    def update_user_status(
        self,
        user_id: int,
        is_active: bool,
        current_user_id: int,
    ) -> AdminUserResponse:

        if user_id == current_user_id and not is_active:
            raise ValueError(
                "No puedes desactivar tu propio usuario administrador."
            )

        row = self.repository.update_user_status(
            user_id=user_id,
            is_active=is_active,
        )

        if not row:
            return None

        return AdminUserResponse(
            id=row[0],
            username=row[1],
            role=row[2],
            is_active=row[3],
            created_at=row[4],
        )

    def reset_user_password(
        self,
        user_id: int,
        password: str,
    ) -> AdminUserResponse:

        password_hash = hash_password(password)

        row = self.repository.update_user_password(
            user_id=user_id,
            password_hash=password_hash,
        )

        if not row:
            return None

        return AdminUserResponse(
            id=row[0],
            username=row[1],
            role=row[2],
            is_active=row[3],
            created_at=row[4],
        )