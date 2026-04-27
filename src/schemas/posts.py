from pydantic import BaseModel
from datetime import datetime
from typing import Optional, List


class PerfilOut(BaseModel):
    nombre: Optional[str] = None
    apellido: Optional[str] = None
    foto_url: Optional[str] = None

    class Config:
        from_attributes = True


class ComentarioOut(BaseModel):
    id: int
    contenido: str
    fecha_creacion: datetime
    perfil: Optional[PerfilOut] = None

    class Config:
        from_attributes = True


class PublicacionOut(BaseModel):
    id: int
    usuario_id: int
    contenido: str
    imagen_url: Optional[str] = None
    video_url: Optional[str] = None
    fecha_creacion: datetime
    perfil: Optional[PerfilOut] = None
    likes_count: int = 0
    liked_by_me: bool = False
    comentarios: List[ComentarioOut] = []

    class Config:
        from_attributes = True


class ComentarioCreate(BaseModel):
    contenido: str


class LikeOut(BaseModel):
    publicacion_id: int
    activo: bool
    likes_count: int