"""Catalog import from CSV/Excel (FR-ADM-2): upload -> preview -> apply -> revert.

All steps need the admin role. The file format is described in
app/modules/catalog/importer.py and backend/README.md.
"""

import uuid

from fastapi import APIRouter, Depends, File, Query, UploadFile, status

from app.api.deps import get_catalog_import_service, require_admin_role
from app.core.exceptions import InvalidInputError
from app.modules.auth.service import AdminPrincipal
from app.modules.catalog.admin_schemas import (
    CatalogImportDetailOut,
    CatalogImportOut,
    ImportListOut,
)
from app.modules.catalog.import_service import CatalogImportService
from app.modules.catalog.importer import MAX_FILE_BYTES

router = APIRouter(prefix="/imports", tags=["admin catalog import"])


@router.post("", status_code=status.HTTP_201_CREATED)
async def upload_import(
    file: UploadFile = File(description="A .csv (UTF-8) or .xlsx file"),
    principal: AdminPrincipal = Depends(require_admin_role),
    service: CatalogImportService = Depends(get_catalog_import_service),
) -> CatalogImportDetailOut:
    """Validates the file and returns a preview: counts of what would change and every row
    error. Nothing in the catalog changes until the import is applied."""
    data = await file.read(MAX_FILE_BYTES + 1)
    if len(data) > MAX_FILE_BYTES:
        raise InvalidInputError(
            f"The file is larger than {MAX_FILE_BYTES // (1024 * 1024)} MB.",
            code="import_too_large",
        )
    record = await service.preview(
        data=data, filename=file.filename or "upload", admin_id=principal.admin_id
    )
    return CatalogImportDetailOut.from_record(record)


@router.get("")
async def list_imports(
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
    _: AdminPrincipal = Depends(require_admin_role),
    service: CatalogImportService = Depends(get_catalog_import_service),
) -> ImportListOut:
    items, total = await service.list_imports(offset=offset, limit=limit)
    return ImportListOut(items=[CatalogImportOut.from_model(i) for i in items], total=total)


@router.get("/{import_id}")
async def get_import(
    import_id: uuid.UUID,
    _: AdminPrincipal = Depends(require_admin_role),
    service: CatalogImportService = Depends(get_catalog_import_service),
) -> CatalogImportDetailOut:
    return CatalogImportDetailOut.from_record(await service.get(import_id))


@router.post("/{import_id}/apply")
async def apply_import(
    import_id: uuid.UUID,
    _: AdminPrincipal = Depends(require_admin_role),
    service: CatalogImportService = Depends(get_catalog_import_service),
) -> CatalogImportDetailOut:
    """Writes the previewed rows in one transaction. If the catalog changed since the preview
    so that rows are no longer valid, nothing is written and the status becomes 'failed'."""
    return CatalogImportDetailOut.from_record(await service.apply(import_id))


@router.post("/{import_id}/revert")
async def revert_import(
    import_id: uuid.UUID,
    _: AdminPrincipal = Depends(require_admin_role),
    service: CatalogImportService = Depends(get_catalog_import_service),
) -> CatalogImportDetailOut:
    """Restores the values the import replaced and deactivates the rows it created. Only the
    most recent applied import can be reverted."""
    return CatalogImportDetailOut.from_record(await service.revert(import_id))
