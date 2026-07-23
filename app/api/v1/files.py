from fastapi import APIRouter, Depends, HTTPException, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.config import settings
from app.crud.file import create_file, get_file_by_id, get_files_by_owner
from app.db.session import get_db
from app.models.user import User
from app.schemas.file import FileDownloadOut, FileOut
from app.services.s3_service import build_object_key, get_presigned_download_url, upload_file

router = APIRouter(prefix="/files", tags=["files"])

MAX_UPLOAD_BYTES = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024


@router.post("/upload", response_model=FileOut, status_code=201)
async def upload(
    file: UploadFile,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    file_bytes = await file.read()

    if len(file_bytes) == 0:
        raise HTTPException(status_code=400, detail="File is empty")
    if len(file_bytes) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"File exceeds the maximum size of {settings.MAX_UPLOAD_SIZE_MB} MB",
        )

    s3_key = build_object_key(current_user.id, file.filename or "unnamed")
    content_type = file.content_type or "application/octet-stream"

    await upload_file(s3_key, file_bytes, content_type)

    db_file = await create_file(
        db,
        owner_id=current_user.id,
        original_filename=file.filename or "unnamed",
        s3_key=s3_key,
        content_type=content_type,
        size=len(file_bytes),
    )
    return db_file


@router.get("", response_model=list[FileOut])
async def list_files(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await get_files_by_owner(db, current_user.id)


@router.get("/{file_id}/download", response_model=FileDownloadOut)
async def download_file(
    file_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    db_file = await get_file_by_id(db, file_id)
    if not db_file or db_file.owner_id != current_user.id:
        raise HTTPException(status_code=404, detail="File not found")

    url = await get_presigned_download_url(db_file.s3_key, db_file.original_filename)
    return FileDownloadOut(download_url=url)
