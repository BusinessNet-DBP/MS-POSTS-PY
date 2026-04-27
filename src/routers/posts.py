import os
import shutil
import uuid
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, status
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session
from jose import JWTError, jwt

from src.database import get_db
from src.models.publicacion import Publicacion, Comentario, Like, Perfil
from src.schemas.posts import PublicacionOut, ComentarioOut, ComentarioCreate, LikeOut
from src.config import settings
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

router = APIRouter(prefix="/api/v1/posts", tags=["posts"])
security = HTTPBearer()

UPLOAD_DIR = settings.UPLOAD_DIR
os.makedirs(UPLOAD_DIR, exist_ok=True)


# ── Helpers ──────────────────────────────────────────────────────────────────

def get_current_user_id(credentials: HTTPAuthorizationCredentials = Depends(security)) -> int:
    """Decodifica el JWT y retorna el usuario_id."""
    token = credentials.credentials
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        user_id: int = payload.get("id") or payload.get("sub")
        if user_id is None:
            raise HTTPException(status_code=401, detail="Token inválido")
        return int(user_id)
    except JWTError:
        raise HTTPException(status_code=401, detail="Token expirado o inválido")


def save_upload(file: UploadFile, subfolder: str) -> str:
    """Guarda el archivo y retorna la URL pública."""
    ext = os.path.splitext(file.filename)[1]
    filename = f"{uuid.uuid4().hex}{ext}"
    dest = os.path.join(UPLOAD_DIR, subfolder, filename)
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    with open(dest, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
    return f"/static/{subfolder}/{filename}"


def build_post_out(pub: Publicacion, usuario_id: int) -> dict:
    """Construye el dict de respuesta para una publicación."""
    likes_activos = [l for l in pub.likes if l.activo]
    perfil = pub.usuario.perfil if pub.usuario else None

    comentarios_out = []
    for c in pub.comentarios:
        if c.deleted_at is None:
            c_perfil = c.usuario.perfil if c.usuario else None
            comentarios_out.append({
                "id": c.id,
                "contenido": c.contenido,
                "fecha_creacion": c.fecha_creacion,
                "perfil": {
                    "nombre": c_perfil.nombre if c_perfil else (c.usuario.username if c.usuario else "Usuario"),
                    "apellido": c_perfil.apellido if c_perfil else None,
                    "foto_url": c_perfil.foto_url if c_perfil else None,
                } if c.usuario else None,
            })

    return {
        "id": pub.id,
        "usuario_id": pub.usuario_id,
        "contenido": pub.contenido,
        "imagen_url": pub.imagen_url,
        "video_url": pub.video_url,
        "fecha_creacion": pub.fecha_creacion,
        "perfil": {
            "nombre": perfil.nombre if perfil else (pub.usuario.username if pub.usuario else "Usuario"),
            "apellido": perfil.apellido if perfil else None,
            "foto_url": perfil.foto_url if perfil else None,
        } if pub.usuario else None,
        "likes_count": len(likes_activos),
        "liked_by_me": any(l.usuario_id == usuario_id and l.activo for l in pub.likes),
        "comentarios": comentarios_out,
    }


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.get("/", response_model=List[PublicacionOut])
def get_posts(
    db: Session = Depends(get_db),
    usuario_id: int = Depends(get_current_user_id),
):
    """Retorna todas las publicaciones activas, ordenadas por fecha descendente."""
    publicaciones = (
        db.query(Publicacion)
        .filter(Publicacion.deleted_at.is_(None))
        .order_by(Publicacion.fecha_creacion.desc())
        .all()
    )
    return [build_post_out(p, usuario_id) for p in publicaciones]


@router.post("/", response_model=PublicacionOut, status_code=status.HTTP_201_CREATED)
def create_post(
    contenido: str = Form(...),
    media: Optional[UploadFile] = File(None),
    db: Session = Depends(get_db),
    usuario_id: int = Depends(get_current_user_id),
):
    """Crea una nueva publicación con texto e imagen/video opcional."""
    imagen_url = None
    video_url = None

    if media and media.filename:
        content_type = media.content_type or ""
        if content_type.startswith("image/"):
            imagen_url = save_upload(media, "images")
        elif content_type.startswith("video/"):
            video_url = save_upload(media, "videos")
        else:
            raise HTTPException(status_code=400, detail="Tipo de archivo no soportado")

    nueva = Publicacion(
        usuario_id=usuario_id,
        contenido=contenido,
        imagen_url=imagen_url,
        video_url=video_url,
    )
    db.add(nueva)
    db.commit()
    db.refresh(nueva)

    # Recargar con relaciones
    pub = db.query(Publicacion).filter(Publicacion.id == nueva.id).first()
    return build_post_out(pub, usuario_id)


@router.post("/{post_id}/like", response_model=LikeOut)
def toggle_like(
    post_id: int,
    db: Session = Depends(get_db),
    usuario_id: int = Depends(get_current_user_id),
):
    """Toggle like: si ya existe lo desactiva/activa, si no existe lo crea."""
    pub = db.query(Publicacion).filter(
        Publicacion.id == post_id,
        Publicacion.deleted_at.is_(None)
    ).first()
    if not pub:
        raise HTTPException(status_code=404, detail="Publicación no encontrada")

    like = db.query(Like).filter(
        Like.usuario_id == usuario_id,
        Like.publicacion_id == post_id
    ).first()

    if like:
        like.activo = not like.activo
    else:
        like = Like(usuario_id=usuario_id, publicacion_id=post_id, activo=True)
        db.add(like)

    db.commit()
    db.refresh(like)

    likes_count = db.query(Like).filter(
        Like.publicacion_id == post_id,
        Like.activo == True
    ).count()

    return {"publicacion_id": post_id, "activo": like.activo, "likes_count": likes_count}


@router.post("/{post_id}/comment", response_model=ComentarioOut, status_code=status.HTTP_201_CREATED)
def add_comment(
    post_id: int,
    body: ComentarioCreate,
    db: Session = Depends(get_db),
    usuario_id: int = Depends(get_current_user_id),
):
    """Agrega un comentario a una publicación."""
    pub = db.query(Publicacion).filter(
        Publicacion.id == post_id,
        Publicacion.deleted_at.is_(None)
    ).first()
    if not pub:
        raise HTTPException(status_code=404, detail="Publicación no encontrada")

    comentario = Comentario(
        usuario_id=usuario_id,
        publicacion_id=post_id,
        contenido=body.contenido,
    )
    db.add(comentario)
    db.commit()
    db.refresh(comentario)

    # Recargar con relaciones
    c = db.query(Comentario).filter(Comentario.id == comentario.id).first()
    perfil = c.usuario.perfil if c.usuario else None
    return {
        "id": c.id,
        "contenido": c.contenido,
        "fecha_creacion": c.fecha_creacion,
        "perfil": {
            "nombre": perfil.nombre if perfil else (c.usuario.username if c.usuario else "Usuario"),
            "apellido": perfil.apellido if perfil else None,
            "foto_url": perfil.foto_url if perfil else None,
        },
    }


@router.delete("/{post_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_post(
    post_id: int,
    db: Session = Depends(get_db),
    usuario_id: int = Depends(get_current_user_id),
):
    """Soft delete: solo el dueño puede borrar su publicación."""
    pub = db.query(Publicacion).filter(
        Publicacion.id == post_id,
        Publicacion.deleted_at.is_(None)
    ).first()
    if not pub:
        raise HTTPException(status_code=404, detail="Publicación no encontrada")
    if pub.usuario_id != usuario_id:
        raise HTTPException(status_code=403, detail="No tienes permiso para borrar esta publicación")

    from datetime import datetime
    pub.deleted_at = datetime.utcnow()
    db.commit()