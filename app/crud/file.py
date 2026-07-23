from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.file import File


async def create_file(
    db: AsyncSession,
    owner_id: int,
    original_filename: str,
    s3_key: str,
    content_type: str,
    size: int,
) -> File:
    file = File(
        owner_id=owner_id,
        original_filename=original_filename,
        s3_key=s3_key,
        content_type=content_type,
        size=size,
    )
    db.add(file)
    await db.commit()
    await db.refresh(file)
    return file


async def get_files_by_owner(db: AsyncSession, owner_id: int) -> list[File]:
    result = await db.execute(
        select(File).where(File.owner_id == owner_id).order_by(File.uploaded_at.desc())
    )
    return list(result.scalars().all())


async def get_file_by_id(db: AsyncSession, file_id: int) -> File | None:
    result = await db.execute(select(File).where(File.id == file_id))
    return result.scalar_one_or_none()
